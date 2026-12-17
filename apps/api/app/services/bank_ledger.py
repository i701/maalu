"""The bank ledger: what the bank reported, read in the background and kept beside the
transactions (`BankEntry`, see `docs/claude/api/banks.md`).

Reading (`read`) pages through each current or savings account's history newest first and keeps
every row as the bank gave it, and the account's holds. It goes back to the connection's
`read_from` the first time (or after that day is moved earlier), and after that only as far as it
takes to see nothing new: a page of rows already kept, older than `RECHECK_DAYS`. Rows wait as `new`
until the review imports them (`matched`) or leaves them out (`ignored`); the review reads them
from here, not from the bank (`preview`).
"""

import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import httpx
from sqlalchemy import and_, case, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm.attributes import flag_modified

from app.banks import BankAuthError, BankUnavailableError, bml
from app.enums import PaymentMethod, TransactionType
from app.models import Account, BankConnection, BankEntry, Transaction, Vendor
from app.schemas import (
    BankFetch,
    BankLedgerSummary,
    ImportCommit,
    ImportPreview,
    ImportRowIn,
    PostPlanned,
    PreviewRow,
)
from app.schemas.imports import MAX_STATEMENT_ROWS
from app.services.bank_connection import BankConnectionService, BankFetchError, _number
from app.services.errors import TransactionRuleError
from app.services.imports import TRANSFER_WINDOW, ImportService
from app.services.notification import data_changed
from app.statements import Statement, StatementRow

logger = logging.getLogger("maalu.banks.ledger")

# How far back every read looks again, to catch a row the bank adds or changes late.
RECHECK_DAYS = 14
# A planned transaction is settled by a linked account's bank row this many days either side of
# its date (rent planned for the 1st, paid on the 3rd).
PLANNED_WINDOW = timedelta(days=7)
# A booked row from BML's `today` list: it has happened, and BML's history will list it once it
# has settled (then its state is "booked").
TODAY = "today"
# A safety stop for one account's read (BML: 15 rows a page, about a year kept, 84 pages seen).
MAX_PAGES = 200


@dataclass
class ReadResult:
    added: int = 0
    changed: int = 0


def _iso_day(value) -> date | None:
    try:
        return date.fromisoformat(str(value or "")[:10])
    except ValueError:
        return None


def _now() -> datetime:
    return datetime.now(UTC)


def _is_transfer(kind: str | None) -> bool:
    """A bank row that moved money between accounts ("Transfer Debit", "Transfer Credit")."""
    return "transfer" in (kind or "").lower()


def _ends(
    rows: list[tuple[date | None, Decimal, Decimal | None]],
) -> tuple[Decimal | None, Decimal | None]:
    """What an account held before its oldest row and after its newest, from the bank's running
    balance on each (day booked, signed amount, balance after). Exact, unlike the bank's balance
    now less every row: that balance can already count a payment its history does not list yet
    (seen on a real account: 24.76 gone from BML's balance, in no row). The first row of the
    oldest day is the one whose balance before it is no other row's balance after; the last of
    the newest day, the one whose balance after is no other row's balance before. (None, None)
    when a row has no running balance or a day's rows cannot be told apart."""
    if not rows or any(day is None or after is None for day, _, after in rows):
        return None, None
    first, last = min(r[0] for r in rows), max(r[0] for r in rows)
    oldest = [(signed, after) for day, signed, after in rows if day == first]
    newest = [(signed, after) for day, signed, after in rows if day == last]
    afters = {after for _, after in oldest}
    starts = [after - signed for signed, after in oldest if after - signed not in afters]
    befores = {after - signed for signed, after in newest}
    ends = [after for _, after in newest if after not in befores]
    if len(starts) != 1 or len(ends) != 1:
        return None, None
    return starts[0], ends[0]


class BankLedgerService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.connections = BankConnectionService(db)
        self.imports = ImportService(db)

    # --- reading ---------------------------------------------------------------------------

    async def read(self, connection: BankConnection) -> ReadResult:
        """Read every current or savings account the connection reaches into the ledger.
        Raises `BankAuthError` (the connection is then `reconnect`) or `BankUnavailableError`."""
        result = ReadResult()
        mine = await self.connections.linkable_accounts(connection.user_id)
        by_number = {a.account_number: a for a in mine if a.account_number}
        async with bml.client() as http:
            token = await self.connections.access_token(connection, http)
            found = await self.connections.call(connection, bml.accounts(http, token))
            self.connections.remember_accounts(connection, found)
            for remote in (r for r in found if r.kind == "casa"):
                account = self.connections.linked_to(
                    mine, connection.bank, remote.id
                ) or by_number.get(_number(remote.number) or "")
                await self._history(connection, http, token, remote, account, result)
                await self._holds(connection, http, token, remote, account, result)
                if account is not None:  # rows read before the number was set
                    await self.db.execute(
                        update(BankEntry)
                        .where(
                            BankEntry.user_id == connection.user_id,
                            BankEntry.bank == connection.bank,
                            BankEntry.remote_account_id == remote.id,
                            BankEntry.account_id.is_(None),
                        )
                        .values(account_id=account.id)
                    )
        await self._match_imported(connection.user_id)
        try:
            async with self.db.begin_nested():
                await self.import_linked(connection)
        except Exception:  # the read is kept all the same; the next read tries the import again
            logger.exception("connection %s: importing into linked accounts failed", connection.id)
        connection.status, connection.last_error = "ok", None
        connection.last_fetched_at = connection.read_ended_at = _now()
        await self.db.flush()
        data_changed(connection.user_id)  # so the bell looks for new rows at its next read
        logger.info(
            "connection %s: read the bank: %d new, %d changed",
            connection.id,
            *vars(result).values(),
        )
        return result

    async def _history(
        self,
        connection: BankConnection,
        http: httpx.AsyncClient,
        token: str,
        remote: bml.RemoteAccount,
        account: Account | None,
        result: ReadResult,
    ) -> None:
        kept = {
            e.external_id: e
            for e in (
                await self.db.scalars(
                    select(BankEntry).where(
                        BankEntry.user_id == connection.user_id,
                        BankEntry.bank == connection.bank,
                        BankEntry.remote_account_id == remote.id,
                        BankEntry.kind == "booked",
                    )
                )
            ).all()
        }
        for entry in kept.values():  # the bank's row is the truth: read again with today's parser
            if (row := bml.to_row(entry.raw)) is not None:
                self._take(entry, entry.raw, row)
        snapshot = next((a for a in connection.accounts if a["id"] == remote.id), {})
        read_from = connection.read_from
        back_to = _iso_day(snapshot.get("read_back_to"))
        # the ledger already reaches back to read_from (None: all the bank keeps), so this read
        # only looks for what is new; an emptied ledger (a reset) is read in full again
        complete = bool(kept) and (
            bool(snapshot.get("read_to_end"))
            or (back_to is not None and read_from is not None and back_to <= read_from)
        )
        recheck = date.today() - timedelta(days=RECHECK_DAYS)
        page, total = 1, 1
        while page <= min(total, MAX_PAGES):
            items, total = await self.connections.call(
                connection, bml.history_page(http, token, remote.id, page)
            )
            if not items:
                break
            rows = [(item, row) for item in items if (row := bml.to_row(item)) is not None]
            if not rows:  # nothing Maalu keeps (zero amounts): the pages after it still count
                page += 1
                continue
            fresh = False
            for item, row in rows:
                if read_from is not None and row.date < read_from:
                    continue
                entry = kept.get(row.reference or "") or await self._settles(
                    connection.user_id, kept, item, row
                )
                if entry is None:
                    entry = self._booked(connection, remote, account, item, row)
                    self.db.add(entry)
                    kept[entry.external_id] = entry
                    result.added += 1
                    fresh = True
                else:
                    if self._update(entry, item, row):
                        result.changed += 1
                    if entry.state == TODAY:  # BML has settled it: its history's row is the one
                        entry.state, entry.raw, entry.changed_at = "booked", item, _now()
                    entry.last_seen_at = _now()
            # BML pages by the day a row was booked; a purchase happened days before that, so its
            # day would stop the read before a later page's rows booked on or after read_from
            oldest_here = min(_iso_day(item.get("bookingDate")) or row.date for item, row in rows)
            if read_from is not None and oldest_here < read_from:
                snapshot["read_back_to"] = read_from.isoformat()  # read all the way back
                flag_modified(connection, "accounts")
                break
            if complete and not fresh and oldest_here < recheck:
                break
            page += 1
        if page > total:  # read to the bank's last page: its history ends there
            snapshot["read_to_end"] = True
            flag_modified(connection, "accounts")
        # what happened today and is not settled yet, so it comes in the same day
        for item in await self.connections.call(connection, bml.today(http, token, remote.id)):
            row = bml.to_row(item, key_by_balance=False)
            if row is None or (read_from is not None and row.date < read_from):
                continue
            entry = kept.get(row.reference or "") or self._listed_before(kept, item, row)
            if entry is None:
                entry = self._booked(connection, remote, account, item, row)
                entry.state = TODAY
                self.db.add(entry)
                kept[entry.external_id] = entry
                result.added += 1
            elif entry.state == TODAY:  # a settled one is the history's to change
                if self._update(entry, item, row):
                    result.changed += 1
                entry.last_seen_at = _now()

    @staticmethod
    def _listed_before(
        kept: dict[str, BankEntry], item: dict, row: StatementRow
    ) -> BankEntry | None:
        """A kept row that a `today` row is, by BML's id with the same direction and amount: kept
        from an earlier read of the list (under a key with the running balance it had then), or
        settled into the history since. Its key alone may not find it."""
        bml_id = item.get("id")
        if not bml_id:
            return None
        return next(
            (
                e
                for e in kept.values()
                if e.raw.get("id") == bml_id and e.type is row.type and e.amount == row.amount
            ),
            None,
        )

    async def _settles(
        self, user_id: uuid.UUID, kept: dict[str, BankEntry], item: dict, row: StatementRow
    ) -> BankEntry | None:
        """The `today` row a settled history row is, when its key differs from it: the same
        direction and amount, and the same BML id or else the same running balance after it (BML
        keeps the id when it settles a row, as far as seen; the balance is the fallback). It is
        re-keyed to the settled row, and so is its transaction's import reference, so nothing
        comes in twice."""
        for old, entry in kept.items():
            if entry.state != TODAY or entry.type is not row.type or entry.amount != row.amount:
                continue
            same_id = bool(item.get("id")) and entry.raw.get("id") == item.get("id")
            if same_id or (row.balance is not None and entry.balance_after == row.balance):
                new = row.reference or old
                del kept[old]
                kept[new] = entry
                entry.external_id = new
                await self.db.execute(
                    update(Transaction)
                    .where(Transaction.user_id == user_id, Transaction.import_ref == old)
                    .values(import_ref=new)
                )
                return entry
        return None

    @staticmethod
    def _booked(
        connection: BankConnection,
        remote: bml.RemoteAccount,
        account: Account | None,
        item: dict,
        row: StatementRow,
    ) -> BankEntry:
        return BankEntry(
            user_id=connection.user_id,
            bank=connection.bank,
            remote_account_id=remote.id,
            account_id=account.id if account else None,
            kind="booked",
            external_id=row.reference or "",
            state="booked",
            type=row.type,
            amount=row.amount,
            currency=remote.currency,
            happened_on=row.date,
            happened_at=row.time,
            booked_on=_iso_day(item.get("bookingDate")),
            counterparty=row.counterparty[:200],
            description=row.description[:1000],
            bank_kind=row.kind[:100],
            payment_method=row.payment_method,
            balance_after=row.balance,
            raw=item,
            status="new",
        )

    @staticmethod
    def _take(entry: BankEntry, item: dict, row: StatementRow) -> bool:
        """Set what Maalu reads from the bank's row on the kept one; True when any of it differs."""
        now = {
            "type": row.type,
            "amount": row.amount,
            "happened_on": row.date,
            "happened_at": row.time,
            "booked_on": _iso_day(item.get("bookingDate")),
            "counterparty": row.counterparty[:200],
            "description": row.description[:1000],
            "bank_kind": row.kind[:100],
            "balance_after": row.balance,
        }
        changed = {k: v for k, v in now.items() if getattr(entry, k) != v}
        for k, v in changed.items():
            setattr(entry, k, v)
        return bool(changed)

    @classmethod
    def _update(cls, entry: BankEntry, item: dict, row: StatementRow) -> bool:
        """Take what the bank changed in a row already kept; True when anything did (a field
        Maalu does not read included: the drawer shows the row as the bank sent it)."""
        if not cls._take(entry, item, row) and entry.raw == item:
            return False
        entry.raw = item
        entry.changed_at = _now()
        return True

    async def _holds(
        self,
        connection: BankConnection,
        http: httpx.AsyncClient,
        token: str,
        remote: bml.RemoteAccount,
        account: Account | None,
        result: ReadResult,
    ) -> None:
        holds, listed = await self.connections.call(connection, bml.holds(http, token, remote.id))
        found = {h.id: h for h in holds}
        kept = {
            e.external_id: e
            for e in (
                await self.db.scalars(
                    select(BankEntry).where(
                        BankEntry.user_id == connection.user_id,
                        BankEntry.bank == connection.bank,
                        BankEntry.remote_account_id == remote.id,
                        BankEntry.kind == "hold",
                    )
                )
            ).all()
        }
        for hold in found.values():
            entry = kept.get(hold.id)
            if entry is None:
                self.db.add(
                    BankEntry(
                        user_id=connection.user_id,
                        bank=connection.bank,
                        remote_account_id=remote.id,
                        account_id=account.id if account else None,
                        kind="hold",
                        external_id=hold.id,
                        state="pending",
                        type=TransactionType.EXPENSE,
                        amount=hold.amount,
                        currency=remote.currency,
                        happened_on=hold.day,
                        counterparty=hold.description[:200],
                        description=hold.description[:1000],
                        bank_kind="Hold",
                        payment_method=PaymentMethod.DEBIT_CARD,
                        raw={"LockedID": hold.id},
                        status="new",
                    )
                )
                result.added += 1
            else:
                entry.last_seen_at = _now()
                if entry.amount != hold.amount or entry.state != "pending":
                    entry.amount, entry.state, entry.changed_at = hold.amount, "pending", _now()
                    result.changed += 1
        for entry in kept.values():  # gone from the bank's list: released (or booked)
            if entry.state == "pending" and listed is not None and entry.external_id not in listed:
                entry.state, entry.changed_at = "released", _now()
                result.changed += 1

    async def _match_imported(self, user_id: uuid.UUID) -> None:
        """Rows an earlier import already brought in are `matched` to that transaction; a matched
        row whose transaction was undone or deleted waits for review again."""
        waiting = (
            await self.db.scalars(
                select(BankEntry).where(
                    BankEntry.user_id == user_id,
                    BankEntry.kind == "booked",
                    BankEntry.status == "new",
                )
            )
        ).all()
        if waiting:
            made = dict(
                (
                    await self.db.execute(
                        select(Transaction.import_ref, Transaction.id).where(
                            Transaction.user_id == user_id,
                            Transaction.import_ref.in_({e.external_id for e in waiting}),
                            Transaction.live(),
                        )
                    )
                ).all()
            )
            for entry in waiting:
                if entry.external_id in made:
                    entry.status, entry.transaction_id = "matched", made[entry.external_id]
        undone = (
            await self.db.scalars(
                select(BankEntry)
                .outerjoin(Transaction, Transaction.id == BankEntry.transaction_id)
                .where(
                    BankEntry.user_id == user_id,
                    BankEntry.status == "matched",
                    or_(BankEntry.transaction_id.is_(None), Transaction.deleted_at.is_not(None)),
                )
            )
        ).all()
        for entry in undone:
            entry.status, entry.transaction_id = "new", None
        # left out, then brought back from the trash: matched again
        back = (
            await self.db.scalars(
                select(BankEntry)
                .join(Transaction, Transaction.id == BankEntry.transaction_id)
                .where(
                    BankEntry.user_id == user_id,
                    BankEntry.status == "ignored",
                    Transaction.deleted_at.is_(None),
                )
            )
        ).all()
        for entry in back:
            entry.status = "matched"

    async def read_now(self, connection_id: uuid.UUID) -> None:
        """One connection's read, for "Read now" (after the response, in the API's own process:
        a first read of a year takes minutes, longer than a request should). Locked like the
        worker's reads, so a second click waits and then only reads what is new. A failure is
        kept as the connection's `last_error`, which the page shows."""
        connection = await self.db.scalar(
            select(BankConnection).where(BankConnection.id == connection_id).with_for_update()
        )
        if connection is None:
            return
        ended = connection.read_ended_at
        try:
            await self.read(connection)
        except (BankAuthError, BankUnavailableError) as exc:
            await self._failed(connection_id, ended, exc)
        await self.db.commit()

    async def _failed(
        self,
        connection_id: uuid.UUID,
        ended: datetime | None,
        exc: BankAuthError | BankUnavailableError,
    ) -> None:
        """A read that did not finish. One the bank broke off keeps none of it (a ledger with this
        read's history but not its holds or balance would look complete) and its reason is the
        connection's `last_error`; a refusal noted that and `reconnect` already, committed. The
        tokens a refresh got are kept: they were committed then. Either way `read_ended_at` says
        it ended, unless another read ended since (`ended` was its value when this one began),
        whose outcome then stands: the rollback, or the refusal's commit, let one in."""
        if isinstance(exc, BankUnavailableError):
            await self.db.rollback()
        connection = await self.db.scalar(
            select(BankConnection)
            .where(BankConnection.id == connection_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if connection is None or connection.read_ended_at != ended:
            return
        if isinstance(exc, BankUnavailableError):
            connection.last_error = str(exc)
        connection.read_ended_at = _now()

    async def read_all(self) -> int:
        """Read every working connection (for the worker); returns how many were read. One that
        fails is logged (and marked `reconnect` when refused) and the rest go on."""
        ids = (
            await self.db.scalars(select(BankConnection.id).where(BankConnection.status == "ok"))
        ).all()
        read = 0
        for connection_id in ids:
            connection = await self.db.scalar(
                select(BankConnection).where(BankConnection.id == connection_id).with_for_update()
            )
            if connection is None or connection.status != "ok":
                continue
            ended = connection.read_ended_at
            try:
                await self.read(connection)
                read += 1
            except (BankAuthError, BankUnavailableError) as exc:  # logged
                await self._failed(connection_id, ended, exc)
            await self.db.commit()
        return read

    async def row_for(self, user_id: uuid.UUID, transaction_id: uuid.UUID) -> BankEntry | None:
        """The bank's row an imported transaction came from, or None (entered by hand, a CSV)."""
        return await self.db.scalar(
            select(BankEntry)
            .where(
                BankEntry.user_id == user_id,
                BankEntry.transaction_id == transaction_id,
                BankEntry.kind == "booked",
            )
            .limit(1)
        )

    async def leave_out(self, user_id: uuid.UUID, transaction_id: uuid.UUID) -> bool:
        """Leave a bank row's transaction out on purpose (a linked account's can't be deleted):
        it goes to the trash and its ledger row is `ignored`, so it is not imported again.
        Restoring it from the trash brings it back, matched again at the next read. False when
        there is no such live transaction of the user's."""
        entry = await self.row_for(user_id, transaction_id)
        transaction = await self.imports.transactions.get(user_id, transaction_id)
        if transaction is None:
            return False
        if entry is None and not transaction.bank_held:
            raise TransactionRuleError("This did not come from your bank: delete it instead")
        # entered by hand on days the bank now holds (linked after it was added): it only goes,
        # since no bank row stands for it
        await self.imports.transactions.trash(transaction, by_bank=True)
        # every bank row it stands for (two for a transfer merged from two of them), keeping their
        # link to it, so none waits for review again while it is in the trash
        await self.db.execute(
            update(BankEntry)
            .where(BankEntry.user_id == user_id, BankEntry.transaction_id == transaction_id)
            .values(status="ignored")
        )
        await self.db.flush()
        return True

    # --- an account's ledger: the bank's rows beside Maalu's ---------------------------------

    # what the rows can be narrowed to (`rows`)
    ROW_FILTERS = ("waiting", "left_out", "not_settled")

    async def _bank_account_of(
        self, user_id: uuid.UUID, account_id: uuid.UUID
    ) -> tuple[Account, BankConnection, dict] | None:
        """The account, and the bank sign-in and bank account its rows come from: the one it is
        linked to, else the one with its number. None when no bank account is it."""
        account = await self.db.scalar(
            select(Account).where(Account.id == account_id, Account.user_id == user_id)
        )
        if account is None:
            return None
        # the latest read first, when two sign-ins reach the same bank account
        connections = sorted(
            await self.connections.list_for_user(user_id),
            key=lambda c: c.last_fetched_at.timestamp() if c.last_fetched_at else 0,
            reverse=True,
        )
        for c in connections:
            for r in c.accounts:
                if r.get("kind") == "casa" and (account.linked_bank, account.linked_ref) == (
                    c.bank,
                    r["id"],
                ):
                    return account, c, r
        for c in connections:
            for r in c.accounts:
                if (
                    r.get("kind") == "casa"
                    and account.account_number
                    and _number(r["number"]) == account.account_number
                ):
                    return account, c, r
        return None

    def _rows_of(self, user_id: uuid.UUID, connection: BankConnection, remote: dict):
        return (
            BankEntry.user_id == user_id,
            BankEntry.bank == connection.bank,
            BankEntry.remote_account_id == remote["id"],
        )

    async def summary(self, user_id: uuid.UUID, account_id: uuid.UUID) -> BankLedgerSummary | None:
        """What the bank says the account holds beside what Maalu says, and what of the bank's
        rows is not in Maalu yet. None when no bank account is this account."""
        found = await self._bank_account_of(user_id, account_id)
        if found is None:
            return None
        account, connection, remote = found
        where = self._rows_of(user_id, connection, remote)
        booked = (*where, BankEntry.kind == "booked")
        signed = case(
            (BankEntry.type == TransactionType.INCOME, BankEntry.amount), else_=-BankEntry.amount
        )
        waiting, waiting_amount = (
            await self.db.execute(
                select(func.count(), func.coalesce(func.sum(signed), 0)).where(
                    *booked, BankEntry.status == "new"
                )
            )
        ).one()
        left_out = await self.db.scalar(
            select(func.count()).where(*booked, BankEntry.status == "ignored")
        )
        not_settled = await self.db.scalar(
            select(func.count()).where(*booked, BankEntry.state == TODAY)
        )
        held = await self.db.scalar(
            select(func.coalesce(func.sum(BankEntry.amount), 0)).where(
                *where, BankEntry.kind == "hold", BankEntry.state == "pending"
            )
        )
        balance = remote.get("ledger_balance")
        bank_balance = Decimal(balance) if balance is not None else None
        maalu_balance = (await self.imports.accounts.present([account]))[0].balance
        return BankLedgerSummary(
            bank=connection.bank,
            number=remote["number"],
            linked=(account.linked_bank, account.linked_ref) == (connection.bank, remote["id"]),
            read_at=connection.last_fetched_at,
            bank_balance=bank_balance,
            maalu_balance=maalu_balance,
            difference=bank_balance - maalu_balance if bank_balance is not None else None,
            waiting=waiting,
            waiting_amount=Decimal(waiting_amount),
            left_out=left_out or 0,
            not_settled=not_settled or 0,
            held=Decimal(held or 0),
        )

    async def rows(
        self,
        user_id: uuid.UUID,
        account_id: uuid.UUID,
        *,
        show: str | None = None,
        limit: int | None = None,
        offset: int = 0,
    ) -> tuple[list[BankEntry], int] | None:
        """The bank's rows for the account, newest first, and how many there are; `show` narrows
        them to one of `ROW_FILTERS`. None when no bank account is this account."""
        found = await self._bank_account_of(user_id, account_id)
        if found is None:
            return None
        _, connection, remote = found
        conditions = [*self._rows_of(user_id, connection, remote), BankEntry.kind == "booked"]
        if show == "waiting":
            conditions.append(BankEntry.status == "new")
        elif show == "left_out":
            conditions.append(BankEntry.status == "ignored")
        elif show == "not_settled":
            conditions.append(BankEntry.state == TODAY)
        total = await self.db.scalar(select(func.count()).where(*conditions)) or 0
        stmt = (
            select(BankEntry)
            .where(*conditions)
            .order_by(
                BankEntry.happened_on.desc(),
                BankEntry.happened_at.desc().nulls_last(),
                BankEntry.first_seen_at.desc(),
                BankEntry.id,
            )
            .offset(offset)
        )
        if limit is not None:
            stmt = stmt.limit(limit)
        return list((await self.db.scalars(stmt)).all()), total

    async def _entry(self, user_id: uuid.UUID, entry_id: uuid.UUID) -> BankEntry | None:
        return await self.db.scalar(
            select(BankEntry).where(BankEntry.id == entry_id, BankEntry.user_id == user_id)
        )

    async def leave_out_row(self, user_id: uuid.UUID, entry_id: uuid.UUID) -> bool:
        """Leave a waiting row out on purpose, so it stops waiting (and is never imported). False
        when there is no such row of the user's."""
        entry = await self._entry(user_id, entry_id)
        if entry is None:
            return False
        if entry.status != "new":
            raise TransactionRuleError("Only a row waiting for review can be left out")
        entry.status = "ignored"
        await self.db.flush()
        return True

    async def bring_back(self, user_id: uuid.UUID, entry_id: uuid.UUID) -> bool:
        """Undo leaving a row out: its transaction comes back from the trash, or, when it never
        had one, it waits for review again (and a linked account imports it at once). False when
        there is no such row of the user's."""
        entry = await self._entry(user_id, entry_id)
        if entry is None:
            return False
        if entry.status != "ignored":
            raise TransactionRuleError("Only a row that was left out can be brought back")
        service = self.imports.transactions
        live = await service.get(user_id, entry.transaction_id) if entry.transaction_id else None
        trashed = (
            await service.get_trashed(user_id, entry.transaction_id)
            if entry.transaction_id and live is None
            else None
        )
        if live is not None:  # restored from the trash already: it is the row's again
            entry.status = "matched"
        elif trashed is not None:
            await service.restore(trashed)
            entry.status = "matched"
        else:
            entry.status, entry.transaction_id = "new", None
        await self.db.flush()
        for connection in await self.connections.list_for_user(user_id):
            if connection.bank == entry.bank and any(
                r["id"] == entry.remote_account_id for r in connection.accounts
            ):
                await self.import_linked(connection)
        return True

    # --- the review ------------------------------------------------------------------------

    async def preview(
        self, user_id: uuid.UUID, connection_id: uuid.UUID, data: BankFetch, *, whole: bool = False
    ) -> ImportPreview:
        """The account's rows waiting for review, as an import preview. Reads the ledger only: the
        bank is read in the background (or with "Read now"). At most `MAX_STATEMENT_ROWS`, the
        oldest, so the review can send them all back (the rest wait for the next review), unless
        `whole` (the linked import, which commits in batches)."""
        account = await self.imports._account(user_id, data.account_id)
        connection = await self.connections.get(user_id, connection_id)
        linked = (account.linked_bank, account.linked_ref)
        remote = next(
            (r for r in connection.accounts if linked == (connection.bank, r["id"])), None
        ) or next(
            (
                r
                for r in connection.accounts
                if account.account_number and _number(r["number"]) == account.account_number
            ),
            None,
        )
        if remote is None:
            raise BankFetchError(
                f'"{account.name}" is not one of the accounts this {connection.bank.upper()} '
                "sign-in reaches. Give it the account number the bank shows for it"
            )
        if remote["currency"] != account.currency:  # its amounts would be taken as the account's
            raise BankFetchError(
                f'"{account.name}" is in {account.currency} but {connection.bank.upper()} '
                f"{remote['number']} is in {remote['currency']}"
            )
        stmt = select(BankEntry).where(
            BankEntry.user_id == user_id,
            BankEntry.bank == connection.bank,
            BankEntry.remote_account_id == remote["id"],
            BankEntry.kind == "booked",
            BankEntry.status == "new",
        )
        if data.since is not None:
            stmt = stmt.where(BankEntry.happened_on >= data.since)
        entries = (await self.db.scalars(stmt)).all()
        rows = sorted(
            (
                StatementRow(
                    date=e.happened_on,
                    time=e.happened_at,
                    type=e.type,
                    amount=e.amount,
                    counterparty=e.counterparty,
                    description=e.description,
                    reference=e.external_id,
                    kind=e.bank_kind,
                    payment_method=e.payment_method,
                    balance=e.balance_after,
                )
                for e in entries
            ),
            key=lambda r: (r.date, r.time is not None, r.time),
        )
        # every row read (whatever the review did with it): what the account held before the
        # oldest and after the newest, from the bank's running balance on the settled ones (today's
        # have none to trust) and then what today's moved
        read = [
            (day, amount if kind is TransactionType.INCOME else -amount, after, state)
            for day, kind, amount, after, state in (
                await self.db.execute(
                    select(
                        BankEntry.booked_on,
                        BankEntry.type,
                        BankEntry.amount,
                        BankEntry.balance_after,
                        BankEntry.state,
                    ).where(
                        BankEntry.user_id == user_id,
                        BankEntry.bank == connection.bank,
                        BankEntry.remote_account_id == remote["id"],
                        BankEntry.kind == "booked",
                    )
                )
            ).all()
        ]
        booked = [(day, signed, after) for day, signed, after, _ in read]
        opening, closing = _ends([r[:3] for r in read if r[3] != TODAY])
        if closing is not None:
            closing += sum((signed for _, signed, _, state in read if state == TODAY), Decimal(0))
        if opening is None or closing is None:  # no running balance: the bank's balance less all
            balance = remote.get("ledger_balance")
            closing = Decimal(balance) if balance is not None else None
            moved = sum((signed for _, signed, _ in booked), Decimal(0))
            opening = closing - moved if closing is not None else None
        if not whole and len(rows) > MAX_STATEMENT_ROWS:
            # the oldest, which the review can send back at once; the rest wait for the next one,
            # so the bank's closing balance is not what these lead to
            rows, closing = rows[:MAX_STATEMENT_ROWS], None
        statement = Statement(
            profile=bml.PROFILE, rows=rows, opening_balance=opening, closing_balance=closing
        )
        return await self.imports.preview_statement(user_id, account, statement, bank_opening=whole)

    # --- linked accounts: rows import themselves -------------------------------------------

    async def import_linked(self, connection: BankConnection) -> int:
        """Import the waiting rows of every account linked through this connection, from its link
        day, without a review: with what the review would suggest (the vendor, its category and
        tags, a remembered transfer), a planned transaction settled by its row, and a transfer
        between two linked accounts made one transfer. A row that may be in already by hand waits
        for the review. Returns how many rows became (or settled) transactions."""
        reached = {r["id"] for r in connection.accounts if r.get("kind") == "casa"}
        accounts = [
            a
            for a in await self.connections.linkable_accounts(connection.user_id)
            if a.linked_bank == connection.bank
            and a.linked_ref in reached
            and a.archived_at is None
        ]
        return sum([await self._import_account(connection, a) for a in accounts])

    async def _import_account(self, connection: BankConnection, account: Account) -> int:
        user_id = connection.user_id
        # locked and read afresh: an unlink from the account itself (no connection lock) may have
        # come since the read loaded it, and then its rows wait for review
        fresh = await self.db.scalar(
            select(Account)
            .where(Account.id == account.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if (
            fresh is None
            or fresh.archived_at is not None
            or fresh.linked_bank != connection.bank
            or fresh.linked_ref != account.linked_ref
            or fresh.linked_ref is None
        ):
            return 0
        account = fresh
        preview = await self.preview(
            user_id,
            connection.id,
            BankFetch(account_id=account.id, since=account.linked_since),
            whole=True,
        )
        rows: list[ImportRowIn] = []
        settled = 0
        paired: set[uuid.UUID] = set()
        for r in preview.rows:
            if r.duplicate in ("reference", "possible"):
                continue  # in already, or perhaps entered by hand: it waits for the review
            if r.duplicate is None:
                plan = await self._settle_planned(account, r)
                if plan is None:  # two planned ones fit as well: the review decides which
                    continue
                if plan:
                    settled += 1
                    continue
            counter = r.transfer_account_id
            if counter is None and r.duplicate is None:
                counter = await self._other_side(account, r, paired)
            own = counter is None
            rows.append(
                ImportRowIn(
                    date=r.date,
                    time=r.time,
                    type=r.type,
                    amount=r.amount,
                    description=r.description or None,
                    reference=r.reference,
                    counterparty=r.counterparty,
                    payment_method=r.payment_method,
                    vendor_name=r.vendor if own else None,
                    category=r.category if own else None,
                    tags=(r.tags or None) if own else None,
                    transfer_account_id=counter,
                    # the other side of a transfer already recorded: left out, as in the review
                    skip=r.duplicate == "transfer",
                )
            )
        number = next(
            (x["number"] for x in connection.accounts if x["id"] == account.linked_ref), ""
        )
        name = f"{connection.bank.upper()} {number} {date.today().isoformat()} (linked)"
        made = 0
        for start in range(0, len(rows), MAX_STATEMENT_ROWS):
            batch, failed = await self.imports.commit(
                user_id,
                ImportCommit(
                    account_id=account.id,
                    filename=name,
                    profile=bml.PROFILE,
                    rows=rows[start : start + MAX_STATEMENT_ROWS],
                    # an empty account starts where the bank's history starts, as the review offers
                    opening_amount=preview.opening_suggestion if start == 0 else None,
                ),
                bank_opening=True,
            )
            made += batch.imported_count
            for f in failed:  # it waits for the review, where the same reason shows
                logger.warning(
                    "connection %s: a row could not import itself into account %s: %s",
                    connection.id,
                    account.id,
                    f.reason,
                )
        if made or settled:
            logger.info(
                "connection %s: %d rows imported by themselves into account %s, %d planned settled",
                connection.id,
                made,
                account.id,
                settled,
            )
        return made + settled

    async def _settle_planned(self, account: Account, row: PreviewRow) -> bool | None:
        """Post the planned transaction a linked account's bank row is, if there is one: the same
        direction within `PLANNED_WINDOW` days of its date, and the same amount, or else the vendor
        the row is suggested for (a bill varies) when only one such is planned. It takes the bank's
        day, time and amount, and is matched to the row. True when one was settled, False when
        none is planned for it, None when two fit as well and the vendor does not tell them
        apart (the row then waits for the review, and both stay planned)."""
        income = row.type == "income"
        kind = TransactionType.INCOME if income else TransactionType.EXPENSE
        side = Transaction.to_account_id if income else Transaction.account_id
        candidates = (
            await self.db.scalars(
                select(Transaction).where(
                    Transaction.user_id == account.user_id,
                    Transaction.live(),
                    Transaction.planned.is_(True),
                    Transaction.transaction_date.between(
                        row.date - PLANNED_WINDOW, row.date + PLANNED_WINDOW
                    ),
                    or_(
                        and_(Transaction.type == kind, Transaction.account_id == account.id),
                        and_(Transaction.type == TransactionType.TRANSFER, side == account.id),
                    ),
                )
            )
        ).all()
        if not candidates:
            return False

        def moves(t: Transaction) -> Decimal | None:  # what it moves in or out of this account
            return t.to_amount if t.type is TransactionType.TRANSFER and income else t.amount

        nearest = sorted(candidates, key=lambda t: abs(t.transaction_date - row.date))
        vendor_id = (
            await self.db.scalar(
                select(Vendor.id).where(
                    Vendor.user_id == account.user_id, Vendor.name == row.vendor
                )
            )
            if row.vendor
            else None
        )

        def one_by_vendor(ts: list[Transaction]) -> Transaction | None:
            same = [t for t in ts if vendor_id and t.vendor_id == vendor_id]
            return same[0] if len(same) == 1 else None

        exact = [t for t in nearest if moves(t) == row.amount]
        if exact:
            # the nearest; two as near (rent and insurance, both 500 on the 1st) only by the
            # vendor, or the row waits for the review rather than settle the wrong one
            gap = abs(exact[0].transaction_date - row.date)
            tied = [t for t in exact if abs(t.transaction_date - row.date) == gap]
            found = tied[0] if len(tied) == 1 else one_by_vendor(tied)
            if found is None:
                return None
        else:
            found = one_by_vendor(nearest)
        if found is None:
            return False
        service = self.imports.transactions
        planned = await service.get(account.user_id, found.id)  # loaded as the service needs it
        if planned is None:
            return False
        try:
            async with self.db.begin_nested():
                posted = await service.post(
                    planned,
                    PostPlanned(
                        transaction_date=row.date,
                        transaction_time=row.time,  # the bank's, or none (a purchase has none)
                        amount=None if planned.type is TransactionType.TRANSFER else row.amount,
                    ),
                    by_bank=True,
                )
                posted.import_ref = row.reference
                await self.db.flush()
        except (
            TransactionRuleError
        ):  # it cannot take the bank's amount (its items no longer add up)
            return False
        await self.db.execute(
            update(BankEntry)
            .where(
                BankEntry.user_id == account.user_id,
                BankEntry.kind == "booked",
                BankEntry.status == "new",
                BankEntry.external_id == row.reference,
            )
            .values(status="matched", transaction_id=posted.id, account_id=account.id)
        )
        return True

    async def _other_side(
        self, account: Account, row: PreviewRow, paired: set[uuid.UUID]
    ) -> uuid.UUID | None:
        """Your other account a row's other half arrived in or left: a transfer between two of
        your accounts the bank reads reaches the ledger as an expense on one and an income on the
        other, the same amount within a day. Only when exactly one waiting row fits, so a
        coincidence never becomes a transfer, and only between two of the bank's transfer rows
        (a purchase and someone's payment of the same amount that day are not one), into an
        account that is not archived. The import makes it one transfer, and the other row is left
        out as its other side when that account is imported or reviewed."""
        if not _is_transfer(row.kind):
            return None
        found = (
            await self.db.execute(
                select(BankEntry.id, BankEntry.account_id)
                .join(Account, Account.id == BankEntry.account_id)
                .where(
                    BankEntry.user_id == account.user_id,
                    Account.archived_at.is_(None),
                    BankEntry.bank_kind.ilike("%transfer%"),
                    BankEntry.kind == "booked",
                    BankEntry.status == "new",
                    BankEntry.account_id.is_not(None),
                    BankEntry.account_id != account.id,
                    BankEntry.currency == account.currency,
                    BankEntry.type
                    == (
                        TransactionType.EXPENSE if row.type == "income" else TransactionType.INCOME
                    ),
                    BankEntry.amount == row.amount,
                    BankEntry.happened_on.between(
                        row.date - TRANSFER_WINDOW, row.date + TRANSFER_WINDOW
                    ),
                )
            )
        ).all()
        free = [(entry_id, account_id) for entry_id, account_id in found if entry_id not in paired]
        if len(free) != 1:
            return None
        paired.add(free[0][0])
        return free[0][1]


async def read_now_in_background(
    connection_id: uuid.UUID, session_factory: async_sessionmaker[AsyncSession]
) -> None:
    """`BankLedgerService.read_now` with its own session (the request's is closed by then)."""
    async with session_factory() as session:
        await BankLedgerService(session).read_now(connection_id)
