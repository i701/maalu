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
from sqlalchemy import case, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm.attributes import flag_modified

from app.banks import BankAuthError, BankUnavailableError, bml
from app.enums import PaymentMethod, TransactionType
from app.models import Account, BankConnection, BankEntry, Transaction
from app.schemas import BankFetch, ImportPreview
from app.services.bank_connection import BankConnectionService, BankFetchError, _number
from app.services.imports import ImportService
from app.services.notification import data_changed
from app.statements import Statement, StatementRow

logger = logging.getLogger("maalu.banks.ledger")

# How far back every read looks again, to catch a row the bank adds or changes late.
RECHECK_DAYS = 14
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
        mine = (
            await self.db.scalars(
                select(Account).where(
                    Account.user_id == connection.user_id, Account.account_number.is_not(None)
                )
            )
        ).all()
        by_number = {a.account_number: a for a in mine}
        async with bml.client() as http:
            token = await self.connections.access_token(connection, http)
            found = await self.connections.call(connection, bml.accounts(http, token))
            self.connections.remember_accounts(connection, found)
            for remote in (r for r in found if r.kind == "casa"):
                account = by_number.get(_number(remote.number) or "")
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
        connection.status, connection.last_error = "ok", None
        connection.last_fetched_at = _now()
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
            rows = [(item, row) for item in items if (row := bml.to_row(item)) is not None]
            if not rows:
                break
            fresh = False
            for item, row in rows:
                if read_from is not None and row.date < read_from:
                    continue
                entry = kept.get(row.reference or "")
                if entry is None:
                    entry = self._booked(connection, remote, account, item, row)
                    self.db.add(entry)
                    kept[entry.external_id] = entry
                    result.added += 1
                    fresh = True
                else:
                    if self._update(entry, item, row):
                        result.changed += 1
                    entry.last_seen_at = _now()
            oldest_here = min(row.date for _, row in rows)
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
        """Take what the bank changed in a row already kept; True when anything did."""
        if not cls._take(entry, item, row):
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
        holds = await self.connections.call(connection, bml.holds(http, token, remote.id))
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
            if entry.state == "pending" and entry.external_id not in found:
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
        try:
            await self.read(connection)
        except BankAuthError:
            return  # noted on the connection (`reconnect`) and committed already
        except BankUnavailableError as exc:
            await self.db.rollback()
            connection = await self.db.get(BankConnection, connection_id)
            if connection is not None:
                connection.last_error = str(exc)
        await self.db.commit()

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
            try:
                await self.read(connection)
                read += 1
            except (BankAuthError, BankUnavailableError):
                pass  # logged; a refusal is noted on the connection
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

    # --- the review ------------------------------------------------------------------------

    async def preview(
        self, user_id: uuid.UUID, connection_id: uuid.UUID, data: BankFetch
    ) -> ImportPreview:
        """The account's rows waiting for review, as an import preview. Reads the ledger only: the
        bank is read in the background (or with "Read now")."""
        account = await self.imports._account(user_id, data.account_id)
        connection = await self.connections.get(user_id, connection_id)
        remote = next(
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
        balance = remote.get("ledger_balance")
        closing = Decimal(balance) if balance is not None else None
        # what the account held before the oldest row the ledger has: the bank's balance at the
        # last read less everything read (every row, whatever the review did with it)
        moved = await self.db.scalar(
            select(
                func.sum(
                    case(
                        (BankEntry.type == TransactionType.INCOME, BankEntry.amount),
                        else_=-BankEntry.amount,
                    )
                )
            ).where(
                BankEntry.user_id == user_id,
                BankEntry.bank == connection.bank,
                BankEntry.remote_account_id == remote["id"],
                BankEntry.kind == "booked",
            )
        )
        statement = Statement(
            profile=bml.PROFILE,
            rows=rows,
            opening_balance=closing - (moved or 0) if closing is not None else None,
            closing_balance=closing,
        )
        return await self.imports.preview_statement(user_id, account, statement)


async def read_now_in_background(
    connection_id: uuid.UUID, session_factory: async_sessionmaker[AsyncSession]
) -> None:
    """`BankLedgerService.read_now` with its own session (the request's is closed by then)."""
    async with session_factory() as session:
        await BankLedgerService(session).read_now(connection_id)
