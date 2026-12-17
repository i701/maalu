import csv
import io
import logging
import uuid
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import Update, and_, case, exists, func, literal, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.banks import bml
from app.enums import TransactionType
from app.models import (
    Account,
    BankConnection,
    BankEntry,
    ImportAlias,
    ImportBatch,
    ImportRow,
    Transaction,
    Vendor,
)
from app.schemas import (
    AccountRef,
    BulkResult,
    ImportBatchResponse,
    ImportCommit,
    ImportPreview,
    ImportRowIn,
    ImportSkipped,
    PreviewRow,
    TransactionCreate,
)
from app.services.account import AccountNotFoundError, AccountService
from app.services.bank_connection import _number
from app.services.errors import TransactionRuleError
from app.services.transaction import TransactionService
from app.services.vendor import normalize_name
from app.statements import Statement, StatementRow, parse_statement

logger = logging.getLogger("maalu.imports")

DEFAULT_CATEGORY = "Uncategorized"
# A transfer between your own accounts shows on the two statements a day or so apart.
TRANSFER_WINDOW = timedelta(days=1)


class ImportNotFoundError(Exception):
    pass


def _signed(row: StatementRow | ImportRowIn) -> Decimal:
    return row.amount if row.type in (TransactionType.INCOME, "income") else -row.amount


def _matched_update(waiting: tuple, matched: dict[str, uuid.UUID], account_id: uuid.UUID) -> Update:
    """Each waiting row's transaction, by its reference, in one statement. The ids are typed as
    the column is: a transaction read back through asyncpg has asyncpg's own UUID, which SQLAlchemy
    does not recognise, and Postgres then takes the CASE for text and refuses it (2026-12-17, in
    production; SQLite, which the tests use, checks no types)."""
    column = BankEntry.transaction_id.type
    return (
        update(BankEntry)
        .where(*waiting, BankEntry.external_id.in_(matched))
        .values(
            status="matched",
            transaction_id=case(
                {ref: literal(tid, column) for ref, tid in matched.items()},
                value=BankEntry.external_id,
            ),
            account_id=account_id,
        )
    )


class ImportService:
    """Bringing a bank statement in: preview what is in it (and what is already in Maalu), then
    create the transactions the user confirmed as one batch that can be undone."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.transactions = TransactionService(db)
        self.accounts = AccountService(db)

    async def _account(self, user_id: uuid.UUID, account_id: uuid.UUID) -> Account:
        account = await self.db.scalar(
            select(Account).where(Account.id == account_id, Account.user_id == user_id)
        )
        if account is None:
            raise AccountNotFoundError
        if account.archived_at is not None:
            raise TransactionRuleError(f'"{account.name}" is archived. Unarchive it to use it')
        return account

    async def _has_transactions(self, account: Account) -> bool:
        """Whether anything live is in the account yet (its own, or a transfer into it)."""
        return (
            await self.db.scalar(
                select(Transaction.id)
                .where(
                    Transaction.user_id == account.user_id,
                    Transaction.live(),
                    or_(
                        Transaction.account_id == account.id,
                        Transaction.to_account_id == account.id,
                    ),
                )
                .limit(1)
            )
        ) is not None

    # --- preview ---------------------------------------------------------------------------

    async def _known_refs(self, user_id: uuid.UUID, account_id: uuid.UUID, refs: set[str]) -> set:
        """References of live transactions an earlier import made for this account."""
        if not refs:
            return set()
        stmt = (
            select(Transaction.import_ref)
            .join(ImportBatch, ImportBatch.id == Transaction.import_batch_id)
            .where(
                Transaction.user_id == user_id,
                ImportBatch.account_id == account_id,
                Transaction.import_ref.in_(refs),
                Transaction.live(),
            )
        )
        return set((await self.db.scalars(stmt)).all())

    async def _neighbours(
        self, user_id: uuid.UUID, account_id: uuid.UUID, statement: Statement
    ) -> list[Transaction]:
        """Live transactions in the account around the statement's dates, to spot ones entered
        by hand or recorded as a transfer from the other account's side."""
        if not statement.rows:
            return []
        first = min(r.date for r in statement.rows) - TRANSFER_WINDOW
        last = max(r.date for r in statement.rows) + TRANSFER_WINDOW
        stmt = select(Transaction).where(
            Transaction.user_id == user_id,
            Transaction.live(),
            Transaction.planned.is_(False),
            or_(Transaction.account_id == account_id, Transaction.to_account_id == account_id),
            Transaction.transaction_date.between(first, last),
        )
        return list((await self.db.scalars(stmt)).all())

    @staticmethod
    def _duplicate(row, account_id, neighbours: list[Transaction], used: set) -> str | None:
        """`transfer`, then `possible`: each existing transaction explains at most one row."""
        for t in neighbours:
            if t.id in used or abs(t.transaction_date - row.date) > TRANSFER_WINDOW:
                continue
            if t.type is TransactionType.TRANSFER:
                out = t.account_id == account_id and row.type is TransactionType.EXPENSE
                arrived = t.to_account_id == account_id and row.type is TransactionType.INCOME
                money = t.amount if out else t.to_amount
                if (out or arrived) and money == row.amount:
                    used.add(t.id)
                    return "transfer"
        for t in neighbours:
            if (
                t.id not in used
                and t.account_id == account_id
                and t.type is row.type
                and t.import_ref is None
                and t.amount == row.amount
                and t.transaction_date == row.date
            ):
                used.add(t.id)
                return "possible"
        return None

    async def _suggestions(self, user_id: uuid.UUID) -> tuple[dict, dict]:
        """Remembered names, and every vendor by its own name, both keyed by normalised text."""
        aliases = {
            a.normalized_text: a
            for a in (
                await self.db.scalars(select(ImportAlias).where(ImportAlias.user_id == user_id))
            ).all()
        }
        vendors = {
            v.normalized_name: v
            for v in (await self.db.scalars(select(Vendor).where(Vendor.user_id == user_id))).all()
        }
        return aliases, vendors

    async def preview(self, user_id: uuid.UUID, account_id: uuid.UUID, content: bytes):
        account = await self._account(user_id, account_id)
        statement = parse_statement(content)  # StatementError says what is wrong with the file
        return await self.preview_statement(user_id, account, statement)

    async def preview_statement(
        self, user_id: uuid.UUID, account: Account, statement: Statement, *, bank_opening=False
    ) -> ImportPreview:
        """What is in a statement (from a file or fetched from the bank) and what Maalu already
        knows about each row. Nothing is saved. A linked account's opening is offered only with
        `bank_opening`: the server's own reading of its bank (the linked import), as `commit`
        takes it only then."""
        known = await self._known_refs(
            user_id, account.id, {r.reference for r in statement.rows if r.reference}
        )
        neighbours = await self._neighbours(user_id, account.id, statement)
        aliases, vendors = await self._suggestions(user_id)
        by_id = {v.id: v for v in vendors.values()}
        used: set = set()
        rows: list[PreviewRow] = []
        for index, r in enumerate(statement.rows):
            key = normalize_name(r.counterparty) if r.counterparty else ""
            alias = aliases.get(key)
            vendor = by_id.get(alias.vendor_id) if alias and alias.vendor_id else vendors.get(key)
            counter = alias.account_id if alias and alias.account_id != account.id else None
            duplicate = (
                "reference"
                if r.reference and r.reference in known
                else self._duplicate(r, account.id, neighbours, used)
            )
            rows.append(
                PreviewRow(
                    index=index,
                    date=r.date,
                    time=r.time,
                    type=r.type.value,
                    amount=r.amount,
                    counterparty=r.counterparty,
                    description=r.description,
                    reference=r.reference,
                    kind=r.kind,
                    payment_method=r.payment_method,
                    balance=r.balance,
                    vendor=vendor.name if vendor else None,
                    category=vendor.default_category if vendor else None,
                    tags=[t.name for t in vendor.default_tags] if vendor else [],
                    transfer_account_id=counter,
                    duplicate=duplicate,
                )
            )
        fresh = [r for r in rows if r.duplicate not in ("reference", "transfer")]
        now = (await self.accounts.present([account]))[0].balance
        after = now + sum((_signed(r) for r in fresh), Decimal(0))
        # An empty account started where the statement starts: what most people expect when they
        # make the account at 0.00 and import, since a bank's history rarely begins at nothing.
        start = statement.opening_balance
        suggest = (
            start is not None
            and start != account.opening_amount
            and (account.linked_ref is None or bank_opening)
            and not await self._has_transactions(account)
        )
        after_opening = after - account.opening_amount + start if suggest else None
        return ImportPreview(
            profile=statement.profile,
            account=AccountRef.model_validate(account),
            opening_balance=statement.opening_balance,
            closing_balance=statement.closing_balance,
            rows=rows,
            new_count=len(fresh),
            duplicate_count=len(rows) - len(fresh),
            balance_now=now,
            balance_after=after,
            balance_matches=None
            if statement.closing_balance is None
            else after == statement.closing_balance,
            opening_suggestion=start if suggest else None,
            balance_after_opening=after_opening,
            opening_matches=None
            if after_opening is None or statement.closing_balance is None
            else after_opening == statement.closing_balance,
        )

    # --- import ----------------------------------------------------------------------------

    async def _counter_account(
        self, user_id: uuid.UUID, account: Account, counter_id: uuid.UUID
    ) -> Account:
        if counter_id == account.id:
            raise TransactionRuleError("A transfer needs a different account")
        counter = await self._account(user_id, counter_id)
        if counter.currency != account.currency:
            raise TransactionRuleError(
                f'"{counter.name}" is in {counter.currency}: enter that transfer by hand'
            )
        return counter

    def _body(self, row: ImportRowIn, account: Account, counter: Account | None):
        if counter is not None:
            out = row.type == "expense"
            return TransactionCreate(
                type=TransactionType.TRANSFER,
                amount=row.amount,
                description=row.description,
                transaction_date=row.date,
                transaction_time=row.time,
                account_id=account.id if out else counter.id,
                to_account_id=counter.id if out else account.id,
                tags=row.tags,
            )
        return TransactionCreate(
            type=TransactionType(row.type),
            amount=row.amount,
            payment_method=row.payment_method,
            category=row.category or DEFAULT_CATEGORY,
            description=row.description,
            transaction_date=row.date,
            transaction_time=row.time,
            account_id=account.id,
            # valued at the account's own rate, as a transfer is (in the base currency it is 1)
            exchange_rate=account.exchange_rate,
            vendor_name=row.vendor_name,
            tags=row.tags,
        )

    async def _remember(self, user_id: uuid.UUID, row: ImportRowIn, made: Transaction) -> None:
        """Keep what the user decided about this name, so the next statement fills it in."""
        key = normalize_name(row.counterparty) if row.counterparty else ""
        if not key:
            return
        vendor_id = made.vendor.id if made.vendor else None
        account_id = made.to_account_id if row.type == "expense" else made.account_id
        if made.type is not TransactionType.TRANSFER:
            account_id = None
        if vendor_id is None and account_id is None:
            return
        if vendor_id and made.vendor and normalize_name(made.vendor.name) == key:
            return  # the name is the vendor's own: found without an alias
        alias = await self.db.scalar(
            select(ImportAlias).where(
                ImportAlias.user_id == user_id, ImportAlias.normalized_text == key
            )
        )
        if alias is None:
            alias = ImportAlias(user_id=user_id, normalized_text=key)
            self.db.add(alias)
        alias.vendor_id, alias.account_id = vendor_id, account_id
        await self.db.flush()

    async def _import_row(
        self,
        user_id: uuid.UUID,
        account: Account,
        batch: ImportBatch,
        row: ImportRowIn,
        *,
        by_bank: bool = False,
    ) -> Transaction:
        counter = (
            await self._counter_account(user_id, account, row.transfer_account_id)
            if row.transfer_account_id
            else None
        )
        body = self._body(row, account, counter)
        made = await self.transactions.create(user_id, body, by_bank=by_bank)
        made.import_batch_id, made.import_ref = batch.id, row.reference
        await self.db.flush()
        await self._remember(user_id, row, made)
        return made

    async def commit(
        self, user_id: uuid.UUID, data: ImportCommit, *, bank_opening: bool = False
    ) -> tuple[ImportBatch, list[ImportSkipped]]:
        """`bank_opening`: the linked import, whose opening is the server's reading of the bank
        (a request's profile is the client's word, so it never sets a linked account's)."""
        account = await self._account(user_id, data.account_id)
        # rows read from the bank: what became of each goes back to its ledger row
        from_bank = data.profile == bml.PROFILE
        if data.opening_amount is not None and data.opening_amount != account.opening_amount:
            if account.linked_ref is not None and not bank_opening:
                raise TransactionRuleError(
                    f'"{account.name}" is linked to its bank, which says what it starts at'
                )
            if await self._has_transactions(account):
                raise TransactionRuleError(
                    f'"{account.name}" already has transactions, so its opening amount stays as '
                    "it is. Change it on the account if it is wrong"
                )
            account.opening_amount = data.opening_amount
        known = await self._known_refs(
            user_id, account.id, {r.reference for r in data.rows if r.reference}
        )
        batch = ImportBatch(
            user_id=user_id, account_id=account.id, filename=data.filename, profile=data.profile
        )
        self.db.add(batch)
        await self.db.flush()
        skipped: list[ImportSkipped] = []
        seen: set[str] = set()
        imported = left_out = 0
        # the bank's own rows (waiting in the ledger for this account) may go into a linked
        # account, as the bank gave them: a row that says other than its ledger row (another
        # amount, day, direction or time the bank gave), a CSV's rows included, is added as if by
        # hand
        refs = {r.reference for r in data.rows if r.reference}
        bank_facts: dict[str, tuple] = (
            {
                ref: (kind, amount, day, at)
                for ref, kind, amount, day, at in (
                    await self.db.execute(
                        select(
                            BankEntry.external_id,
                            BankEntry.type,
                            BankEntry.amount,
                            BankEntry.happened_on,
                            BankEntry.happened_at,
                        ).where(
                            BankEntry.user_id == user_id,
                            BankEntry.kind == "booked",
                            BankEntry.status == "new",
                            BankEntry.account_id == account.id,
                            BankEntry.external_id.in_(refs),
                        )
                    )
                ).all()
            }
            if from_bank and refs
            else {}
        )

        async def as_the_bank_says(row: ImportRowIn) -> bool:
            facts = bank_facts.get(row.reference or "")
            if facts is None:
                return False
            kind, amount, day, at = facts
            if (kind, amount, day) != (TransactionType(row.type), row.amount, row.date):
                return False
            if at is not None and row.time != at:  # the bank's time; one it gave none is yours
                return False
            if row.transfer_account_id is None:
                return True
            # a transfer: the other account's side needs its own bank's word when that bank holds
            # the day, or this row would add to it what its bank never reported
            counter = await self._account(user_id, row.transfer_account_id)
            return not counter.bank_holds(row.date) or await self._other_side_waits(
                user_id, counter, row
            )

        matched: dict[str, uuid.UUID] = {}
        ignored: set[str] = set()
        for index, row in enumerate(data.rows):
            made: Transaction | None = None
            outcome, reason = "imported", None
            if row.skip:
                outcome, left_out = "left_out", left_out + 1
            elif row.reference and (row.reference in known or row.reference in seen):
                outcome, reason = "skipped", "Already imported"
            else:
                try:
                    # a savepoint, so one row going wrong undoes only itself
                    async with self.db.begin_nested():
                        made = await self._import_row(
                            user_id, account, batch, row, by_bank=await as_the_bank_says(row)
                        )
                except (TransactionRuleError, AccountNotFoundError) as exc:
                    outcome, reason = "failed", str(exc) or "Account not found"
                except Exception:  # never let one bad row take the whole import down
                    logger.exception("importing row %d failed", index + 1)
                    outcome, reason = "failed", "Something went wrong with this row"
            if outcome == "imported":
                imported += 1
                if row.reference:
                    seen.add(row.reference)
                    if from_bank and made is not None:
                        matched[row.reference] = made.id
            elif outcome == "left_out" and from_bank and row.reference:
                ignored.add(row.reference)
            elif outcome != "left_out":
                skipped.append(ImportSkipped(index=index, outcome=outcome, reason=reason or ""))
            self.db.add(
                ImportRow(
                    batch_id=batch.id,
                    position=index + 1,
                    transaction_date=row.date,
                    transaction_time=row.time,
                    type=row.type,
                    amount=row.amount,
                    counterparty=row.counterparty,
                    description=row.description,
                    reference=row.reference,
                    outcome=outcome,
                    reason=reason,
                    transaction_id=made.id if made is not None else None,
                )
            )
        batch.imported_count = imported
        batch.skipped_count = left_out + len(skipped)
        await self._settle_ledger(user_id, account, matched, ignored)
        await self.db.flush()
        return batch, skipped

    async def _other_side_waits(
        self, user_id: uuid.UUID, counter: Account, row: ImportRowIn
    ) -> bool:
        """Whether the other account's bank reported the transfer's other half: a waiting row
        there in the opposite direction, the same amount, within `TRANSFER_WINDOW`."""
        other = TransactionType.INCOME if row.type == "expense" else TransactionType.EXPENSE
        return bool(
            await self.db.scalar(
                select(
                    exists().where(
                        BankEntry.user_id == user_id,
                        BankEntry.account_id == counter.id,
                        BankEntry.kind == "booked",
                        BankEntry.status == "new",
                        BankEntry.type == other,
                        BankEntry.amount == row.amount,
                        BankEntry.happened_on.between(
                            row.date - TRANSFER_WINDOW, row.date + TRANSFER_WINDOW
                        ),
                    )
                )
            )
        )

    async def _remotes_of(self, user_id: uuid.UUID, account: Account) -> set[str]:
        """The bank accounts an account's rows come from: the one it is linked to, and any a bank
        connection reaches with its number."""
        found = {account.linked_ref} if account.linked_ref else set()
        if account.account_number:
            connections = (
                await self.db.scalars(
                    select(BankConnection).where(BankConnection.user_id == user_id)
                )
            ).all()
            found |= {
                r["id"]
                for c in connections
                for r in c.accounts
                if _number(str(r.get("number", ""))) == account.account_number
            }
        return found

    async def _settle_ledger(
        self,
        user_id: uuid.UUID,
        account: Account,
        matched: dict[str, uuid.UUID],
        ignored: set[str],
    ) -> None:
        """Bank ledger rows the review imported are `matched` to their transaction; ones it left
        out are `ignored`, so they stop waiting. Both now belong to the account (a row read before
        the account had its number has none yet, so it is taken only from a bank account that is
        this one's); another account's rows are never touched, a reference sent for this one
        notwithstanding. One statement each, however many rows."""
        if not matched and not ignored:
            return
        remotes = await self._remotes_of(user_id, account)
        waiting = (
            BankEntry.user_id == user_id,
            BankEntry.kind == "booked",
            BankEntry.status == "new",
            or_(
                BankEntry.account_id == account.id,
                and_(BankEntry.account_id.is_(None), BankEntry.remote_account_id.in_(remotes)),
            ),
        )
        if matched:
            await self.db.execute(_matched_update(waiting, matched, account.id))
        if ignored:
            await self.db.execute(
                update(BankEntry)
                .where(*waiting, BankEntry.external_id.in_(ignored))
                .values(status="ignored", account_id=account.id)
            )

    # --- history and undo ------------------------------------------------------------------

    async def get(self, user_id: uuid.UUID, batch_id: uuid.UUID) -> ImportBatch | None:
        return await self.db.scalar(
            select(ImportBatch).where(ImportBatch.id == batch_id, ImportBatch.user_id == user_id)
        )

    async def list_for_user(
        self, user_id: uuid.UUID, *, limit: int | None = None, offset: int = 0
    ) -> list[ImportBatch]:
        stmt = (
            select(ImportBatch)
            .where(ImportBatch.user_id == user_id)
            .order_by(ImportBatch.created_at.desc(), ImportBatch.id)
        )
        if limit is not None:
            stmt = stmt.limit(limit).offset(offset)
        return list((await self.db.scalars(stmt)).all())

    async def count_for_user(self, user_id: uuid.UUID) -> int:
        stmt = select(func.count(ImportBatch.id)).where(ImportBatch.user_id == user_id)
        return (await self.db.scalar(stmt)) or 0

    async def present(self, batches: list[ImportBatch]) -> list[ImportBatchResponse]:
        ids = [b.id for b in batches]
        live: dict = {}
        if ids:
            stmt = (
                select(Transaction.import_batch_id, func.count(Transaction.id))
                .where(Transaction.import_batch_id.in_(ids), Transaction.live())
                .group_by(Transaction.import_batch_id)
            )
            live = dict((await self.db.execute(stmt)).all())
        account_ids = {b.account_id for b in batches if b.account_id}
        accounts = {}
        if account_ids:
            found = await self.db.scalars(select(Account).where(Account.id.in_(account_ids)))
            accounts = {a.id: a for a in found}
        return [
            ImportBatchResponse(
                id=b.id,
                account=AccountRef.model_validate(accounts[b.account_id])
                if b.account_id in accounts
                else None,
                filename=b.filename,
                profile=b.profile,
                imported_count=b.imported_count,
                skipped_count=b.skipped_count,
                transaction_count=live.get(b.id, 0),
                created_at=b.created_at,
            )
            for b in batches
        ]

    async def undo(self, batch: ImportBatch) -> BulkResult:
        """Move everything the import made, that is still live, to the trash: a linked account's
        bank rows too (they wait in the ledger again)."""
        stmt = select(Transaction.id).where(
            Transaction.import_batch_id == batch.id, Transaction.live()
        )
        ids = list((await self.db.scalars(stmt)).all())
        if not ids:
            return BulkResult(updated=0, skipped=[])
        result = await self.transactions.bulk_trash(batch.user_id, ids, by_bank=True)
        # their bank rows wait for review again now, not only after the next read
        kept = {s.id for s in result.skipped}
        await self.db.execute(
            update(BankEntry)
            .where(
                BankEntry.user_id == batch.user_id,
                BankEntry.status == "matched",
                BankEntry.transaction_id.in_([i for i in ids if i not in kept]),
            )
            .values(status="new", transaction_id=None)
        )
        return result

    # --- the report ------------------------------------------------------------------------

    async def report(self, batch: ImportBatch) -> str:
        """A CSV of every row of the import and what became of it, for the user to keep or check
        against the bank. Text from the bank is made safe to open in a spreadsheet."""
        rows = (
            await self.db.scalars(
                select(ImportRow).where(ImportRow.batch_id == batch.id).order_by(ImportRow.position)
            )
        ).all()
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(REPORT_HEADER)
        for r in rows:
            writer.writerow(
                [
                    r.position,
                    r.transaction_date.isoformat(),
                    r.transaction_time.isoformat() if r.transaction_time else "",
                    r.type,
                    f"{r.amount:.2f}",
                    _safe(r.counterparty),
                    _safe(r.description or ""),
                    _safe(r.reference or ""),
                    OUTCOME_LABELS.get(r.outcome, r.outcome),
                    _safe(r.reason or ""),
                ]
            )
        return out.getvalue()


REPORT_HEADER = [
    "Row",
    "Date",
    "Time",
    "Type",
    "Amount",
    "Counterparty",
    "Description",
    "Reference",
    "Result",
    "Reason",
]
OUTCOME_LABELS = {
    "imported": "Imported",
    "skipped": "Skipped",
    "left_out": "Left out",
    "failed": "Failed",
}


def _safe(text: str) -> str:
    """A cell that starts like a spreadsheet formula is shown as text instead."""
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text
