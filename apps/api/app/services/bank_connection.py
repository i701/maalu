import hashlib
import json
import logging
import uuid
from collections.abc import Awaitable
from datetime import UTC, datetime, timedelta

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.banks import BankAuthError, BankUnavailableError, bml
from app.models import Account, BankConnection
from app.schemas import (
    BankAccountLink,
    BankConnectionCreate,
    BankConnectionResponse,
    BankFetch,
    ImportPreview,
)
from app.schemas.account import normalize_account_number
from app.services.imports import ImportService
from app.statements import MAX_STATEMENT_ROWS, Statement, StatementRow
from app.two_factor import decrypt_secret, encrypt_secret

# A first fetch with no date and nothing imported yet stops here (BML pages hold a few dozen rows).
MAX_PAGES = 100
# An access token this close to its end is refreshed first.
EXPIRY_MARGIN = timedelta(minutes=2)
# The worker refreshes a connection's tokens this long after the last refresh, whether or not
# anyone fetched, so the refresh token is renewed before it can run out (BML's access token lasts
# 21 days; how long a refresh token lasts is not known). Each refresh replaces the refresh token,
# so refreshing more often only adds chances to lose one in flight.
KEEP_FRESH_EVERY = timedelta(hours=12)

logger = logging.getLogger("maalu.banks.connections")


class BankConnectionNotFoundError(Exception):
    pass


class BankFetchError(Exception):
    """The account cannot be fetched from this connection. The message is safe to show."""


def _fingerprint(token: str) -> str:
    """A short hash of a token for the logs: shows that it changed without showing it."""
    return hashlib.sha256(token.encode()).hexdigest()[:8]


def _number(value: str) -> str | None:
    try:
        return normalize_account_number(value)
    except ValueError:  # a number in a shape Maalu's accounts never hold
        return None


class BankConnectionService:
    """Bank sign-ins Maalu keeps (`BankConnection`) and fetching an account's new rows from the
    bank into the import review. The bank's answer is never saved as transactions here: the rows
    go through `ImportService.preview_statement` and the user commits what they confirm."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.imports = ImportService(db)

    async def list_for_user(
        self, user_id: uuid.UUID, *, limit: int | None = None, offset: int = 0
    ) -> list[BankConnection]:
        stmt = (
            select(BankConnection)
            .where(BankConnection.user_id == user_id)
            .order_by(BankConnection.created_at, BankConnection.id)
            .offset(offset)
        )
        if limit is not None:
            stmt = stmt.limit(limit)
        return list((await self.db.scalars(stmt)).all())

    async def count_for_user(self, user_id: uuid.UUID) -> int:
        stmt = select(func.count(BankConnection.id)).where(BankConnection.user_id == user_id)
        return (await self.db.scalar(stmt)) or 0

    async def get(self, user_id: uuid.UUID, connection_id: uuid.UUID, *, lock: bool = False):
        stmt = select(BankConnection).where(
            BankConnection.id == connection_id, BankConnection.user_id == user_id
        )
        # one fetch at a time per connection, so two never spend the same refresh token
        connection = await self.db.scalar(stmt.with_for_update() if lock else stmt)
        if connection is None:
            raise BankConnectionNotFoundError
        return connection

    async def present(
        self, user_id: uuid.UUID, connections: list[BankConnection]
    ) -> list[BankConnectionResponse]:
        mine = (
            await self.db.scalars(
                select(Account).where(
                    Account.user_id == user_id, Account.account_number.is_not(None)
                )
            )
        ).all()
        by_number = {a.account_number: a for a in mine}
        out = []
        for c in connections:
            links = []
            for remote in c.accounts:
                match = by_number.get(_number(remote["number"]) or "")
                links.append(
                    BankAccountLink(
                        number=remote["number"],
                        name=remote["name"],
                        currency=remote["currency"],
                        kind=remote["kind"],
                        account_id=match.id if match else None,
                        account_name=match.name if match else None,
                        can_fetch=remote["kind"] == "casa",
                    )
                )
            out.append(
                BankConnectionResponse(
                    id=c.id,
                    bank=c.bank,
                    status="reconnect" if c.status == "reconnect" else "ok",
                    last_error=c.last_error,
                    last_fetched_at=c.last_fetched_at,
                    created_at=c.created_at,
                    accounts=links,
                )
            )
        return out

    # --- the stored sign-in ----------------------------------------------------------------

    @staticmethod
    def _save_tokens(connection: BankConnection, device_id: str, tokens: bml.Tokens) -> None:
        connection.credentials = encrypt_secret(
            json.dumps(
                {
                    "device_id": device_id,
                    "refresh_token": tokens.refresh_token,
                    "access_token": tokens.access_token,
                    "expires_at": tokens.expires_at.isoformat(),
                    "refreshed_at": datetime.now(UTC).isoformat(),
                }
            )
        )

    async def _refused(self, connection: BankConnection, exc: BankAuthError) -> None:
        """Note that the bank wants a new sign-in. Committed now: the request is about to fail,
        which would roll the note back."""
        connection.status, connection.last_error = "reconnect", str(exc)
        await self.db.commit()

    async def _call[T](self, connection: BankConnection, call: Awaitable[T]) -> T:
        try:
            return await call
        except BankAuthError as exc:
            logger.warning("connection %s: BML refused the sign-in: %s", connection.id, exc)
            await self._refused(connection, exc)
            raise
        except BankUnavailableError as exc:
            logger.warning("connection %s: %s", connection.id, exc)
            raise

    async def _credentials(self, connection: BankConnection) -> dict:
        stored = decrypt_secret(connection.credentials)
        if stored is None:
            exc = BankAuthError(
                "Maalu can no longer read this BML sign-in (the server's SECRET_KEY changed). "
                "Connect BML again"
            )
            logger.warning("connection %s: %s", connection.id, exc)
            await self._refused(connection, exc)
            raise exc
        return json.loads(stored)

    async def _refresh(
        self, connection: BankConnection, http: httpx.AsyncClient, creds: dict, why: str
    ) -> bml.Tokens:
        tokens = await self._call(
            connection, bml.refresh(http, creds["device_id"], creds["refresh_token"])
        )
        self._save_tokens(connection, creds["device_id"], tokens)
        # kept even if what follows fails: the old refresh token may already be spent
        await self.db.commit()
        logger.info(
            "connection %s: refreshed the BML token (%s); access token good until %s; "
            "refresh token %s -> %s",
            connection.id,
            why,
            tokens.expires_at.isoformat(timespec="minutes"),
            _fingerprint(creds["refresh_token"]),
            _fingerprint(tokens.refresh_token),
        )
        return tokens

    async def _access_token(self, connection: BankConnection, http: httpx.AsyncClient) -> str:
        creds = await self._credentials(connection)
        expires = datetime.fromisoformat(creds["expires_at"])
        if creds.get("access_token") and expires - EXPIRY_MARGIN > datetime.now(UTC):
            return creds["access_token"]
        tokens = await self._refresh(connection, http, creds, "the access token ran out")
        return tokens.access_token

    async def keep_fresh(self, every: timedelta = KEEP_FRESH_EVERY) -> int:
        """Refresh the tokens of each working connection last refreshed at least `every` ago
        (for the worker). Returns how many were refreshed. A refusal marks that connection
        `reconnect`; a bank that cannot be reached is tried again on the next run."""
        ids = (
            await self.db.scalars(select(BankConnection.id).where(BankConnection.status == "ok"))
        ).all()
        refreshed = 0
        for connection_id in ids:
            # locked like a fetch, so the two never spend the same refresh token
            connection = await self.db.scalar(
                select(BankConnection).where(BankConnection.id == connection_id).with_for_update()
            )
            try:
                if connection is not None and connection.status == "ok":
                    creds = await self._credentials(connection)
                    last = creds.get("refreshed_at")
                    if last is None or datetime.now(UTC) - datetime.fromisoformat(last) >= every:
                        async with bml.client() as http:
                            await self._refresh(connection, http, creds, "kept fresh by the worker")
                        refreshed += 1
            except (BankAuthError, BankUnavailableError):
                pass  # logged, and a refusal is noted on the connection
            await self.db.commit()
        return refreshed

    @staticmethod
    def _remember_accounts(connection: BankConnection, found: list[bml.RemoteAccount]) -> None:
        connection.accounts = [
            {"id": a.id, "number": a.number, "name": a.name, "currency": a.currency, "kind": a.kind}
            for a in found
        ]

    # --- connect, remove -------------------------------------------------------------------

    async def create(self, user_id: uuid.UUID, data: BankConnectionCreate) -> BankConnection:
        """Check the refresh token works (BML may replace it, so the connection is saved at once)
        and note the accounts it reaches. Raises `BankAuthError` when BML refuses the token."""
        async with bml.client() as http:
            tokens = await bml.refresh(http, data.device_id, data.refresh_token)
            connection = BankConnection(user_id=user_id, bank=data.bank, accounts=[])
            self._save_tokens(connection, data.device_id, tokens)
            self.db.add(connection)
            await self.db.commit()
            logger.info(
                "connection %s: connected BML; access token good until %s; refresh token %s -> %s",
                connection.id,
                tokens.expires_at.isoformat(timespec="minutes"),
                _fingerprint(data.refresh_token),
                _fingerprint(tokens.refresh_token),
            )
            try:
                self._remember_accounts(connection, await bml.accounts(http, tokens.access_token))
            except (BankAuthError, BankUnavailableError) as exc:
                # connected all the same: `list_accounts` (Settings' "List accounts again") tries
                # again, as a fetch needs an account matched to one of them first
                connection.last_error = str(exc)
        await self.db.flush()
        return connection

    async def list_accounts(self, user_id: uuid.UUID, connection_id: uuid.UUID) -> BankConnection:
        """Ask the bank again which accounts the sign-in reaches: when it could not say while
        connecting (a fetch needs an account matched to one of them first, so without this the
        connection would be stuck), or to pick up a new account. Raises `BankAuthError` (the
        connection is then `reconnect`) or `BankUnavailableError`."""
        connection = await self.get(user_id, connection_id, lock=True)
        async with bml.client() as http:
            token = await self._access_token(connection, http)
            found = await self._call(connection, bml.accounts(http, token))
        self._remember_accounts(connection, found)
        connection.status, connection.last_error = "ok", None  # the sign-in works after all
        await self.db.flush()
        return connection

    async def delete(self, user_id: uuid.UUID, connection_id: uuid.UUID) -> None:
        await self.db.delete(await self.get(user_id, connection_id))
        await self.db.flush()

    # --- fetch -----------------------------------------------------------------------------

    async def preview(
        self, user_id: uuid.UUID, connection_id: uuid.UUID, data: BankFetch
    ) -> ImportPreview:
        """The account's rows from the bank, newest back to the first one an earlier import
        already brought in (or to `since`), as an import preview."""
        account = await self.imports._account(user_id, data.account_id)
        connection = await self.get(user_id, connection_id, lock=True)
        async with bml.client() as http:
            token = await self._access_token(connection, http)
            found = await self._call(connection, bml.accounts(http, token))
            self._remember_accounts(connection, found)
            remote = next(
                (
                    r
                    for r in found
                    if account.account_number and _number(r.number) == account.account_number
                ),
                None,
            )
            if remote is None:
                raise BankFetchError(
                    f'"{account.name}" is not one of the accounts this BML sign-in reaches. Give '
                    "it the account number BML shows for it"
                )
            if remote.kind != "casa":
                raise BankFetchError("Only current and savings accounts can be fetched for now")
            if remote.currency != account.currency:
                raise BankFetchError(
                    f'"{account.name}" is in {account.currency} but the BML account is in '
                    f"{remote.currency}"
                )
            rows = await self._history(user_id, account, connection, http, token, remote, data)
        connection.status, connection.last_error = "ok", None
        connection.last_fetched_at = datetime.now(UTC)
        statement = Statement(profile=bml.PROFILE, rows=rows, closing_balance=remote.ledger_balance)
        return await self.imports.preview_statement(user_id, account, statement)

    async def _history(
        self,
        user_id: uuid.UUID,
        account: Account,
        connection: BankConnection,
        http: httpx.AsyncClient,
        token: str,
        remote: bml.RemoteAccount,
        data: BankFetch,
    ) -> list[StatementRow]:
        """Pages newest first, until one reaches a row already imported, a day before `since`
        or the last page. Oldest first in the answer, like a statement. A fetch the page or row
        limit would cut short is refused (`BankFetchError`), as an oversized CSV is: a review
        missing older rows would look complete, and the next fetch stops at what it imported, so
        they could never be fetched."""
        rows: list[StatementRow] = []
        page, pages = 1, 1
        stopped = False  # by a row already imported, `since`, or an empty page: all is read
        while page <= min(pages, MAX_PAGES) and len(rows) < MAX_STATEMENT_ROWS:
            items, pages = await self._call(
                connection, bml.history_page(http, token, remote.id, page)
            )
            fetched = [r for r in map(bml.to_row, items) if r is not None]
            if not fetched:
                stopped = True
                break
            known = await self.imports._known_refs(
                user_id, account.id, {r.reference for r in fetched if r.reference}
            )
            rows += [
                r
                for r in fetched
                if r.reference not in known and (data.since is None or r.date >= data.since)
            ]
            reached_since = data.since is not None and min(r.date for r in fetched) < data.since
            if known or reached_since:
                stopped = True
                break
            page += 1
        logger.info(
            "connection %s: read %d of %d pages of the account ending %s, %d new rows",
            connection.id,
            page if stopped else page - 1,
            pages,
            remote.number[-4:],
            len(rows),
        )
        if not (stopped or page > pages) or len(rows) > MAX_STATEMENT_ROWS:
            raise BankFetchError(
                f"BML has more new rows for this account than one review takes (at most "
                f"{MAX_STATEMENT_ROWS} rows from {MAX_PAGES} pages). Choose a later day under "
                "“Only rows from”, or import BML's statement as a CSV"
            )
        rows.reverse()  # BML lists the newest first; same-day rows keep their order
        rows.sort(key=lambda r: r.date)
        return rows
