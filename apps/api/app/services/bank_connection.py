import hashlib
import json
import logging
import uuid
from collections.abc import Awaitable
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import httpx
from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.banks import BankAuthError, BankUnavailableError, bml
from app.enums import AccountGroup
from app.models import Account, BankConnection, BankEntry
from app.schemas import (
    AccountCreate,
    BankAccountLink,
    BankConnectionCreate,
    BankConnectionResponse,
    BankLink,
    BmlSignInFinish,
)
from app.schemas.account import normalize_account_number
from app.services.account import AccountNotFoundError, AccountService
from app.services.errors import TransactionRuleError
from app.services.exchange_rate import MarketRateUnavailableError, market_rate
from app.services.notification import data_changed
from app.two_factor import decrypt_secret, encrypt_secret

# An access token this close to its end is refreshed first.
EXPIRY_MARGIN = timedelta(minutes=2)
# The worker refreshes a connection's tokens this long after the last refresh, whether or not
# anyone fetched, so the refresh token is renewed before it can run out (BML's access token lasts
# 21 days; how long a refresh token lasts is not known). Each refresh replaces the refresh token,
# so refreshing more often only adds chances to lose one in flight.
KEEP_FRESH_EVERY = timedelta(hours=12)
# How long a started BML sign-in can be finished (BML's own code lasts only minutes).
SIGN_IN_FOR = timedelta(minutes=15)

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
    """Bank sign-ins Maalu keeps (`BankConnection`): connecting, the tokens, and the accounts
    each reaches. Reading the bank into the ledger is `BankLedgerService`'s."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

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
        mine = await self.linkable_accounts(user_id)
        by_number = {a.account_number: a for a in mine if a.account_number}
        # per bank account: rows waiting for review, and what the bank is holding
        waiting: dict[str, int] = dict(
            (
                await self.db.execute(
                    select(BankEntry.remote_account_id, func.count())
                    .where(
                        BankEntry.user_id == user_id,
                        BankEntry.kind == "booked",
                        BankEntry.status == "new",
                    )
                    .group_by(BankEntry.remote_account_id)
                )
            ).all()
        )
        held: dict[str, Decimal] = dict(
            (
                await self.db.execute(
                    select(BankEntry.remote_account_id, func.sum(BankEntry.amount))
                    .where(
                        BankEntry.user_id == user_id,
                        BankEntry.kind == "hold",
                        BankEntry.state == "pending",
                    )
                    .group_by(BankEntry.remote_account_id)
                )
            ).all()
        )
        out = []
        for c in connections:
            links = []
            for remote in c.accounts:
                linked = self.linked_to(mine, c.bank, remote["id"])
                match = linked or by_number.get(_number(remote["number"]) or "")
                links.append(
                    BankAccountLink(
                        number=remote["number"],
                        name=remote["name"],
                        currency=remote["currency"],
                        kind=remote["kind"],
                        account_id=match.id if match else None,
                        account_name=match.name if match else None,
                        linked=linked is not None,
                        linked_since=linked.linked_since if linked else None,
                        can_fetch=remote["kind"] == "casa",
                        waiting=waiting.get(remote["id"], 0),
                        held=held.get(remote["id"], Decimal(0)),
                    )
                )
            out.append(
                BankConnectionResponse(
                    id=c.id,
                    bank=c.bank,
                    status="reconnect" if c.status == "reconnect" else "ok",
                    last_error=c.last_error,
                    last_fetched_at=c.last_fetched_at,
                    read_ended_at=c.read_ended_at,
                    read_from=c.read_from,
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
        data_changed(connection.user_id)  # so "connect again" shows at the bell's next look

    async def call[T](self, connection: BankConnection, call: Awaitable[T]) -> T:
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
        tokens = await self.call(
            connection, bml.refresh(http, creds["device_id"], creds["refresh_token"])
        )
        self._save_tokens(connection, creds["device_id"], tokens)
        # kept even if what follows fails: the old refresh token may already be spent
        await self.db.commit()
        # the commit ended the lock a read or the worker holds on the connection: take it again,
        # so a second read still waits for this one
        await self.db.execute(
            select(BankConnection.id).where(BankConnection.id == connection.id).with_for_update()
        )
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

    async def access_token(self, connection: BankConnection, http: httpx.AsyncClient) -> str:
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
    def remember_accounts(connection: BankConnection, found: list[bml.RemoteAccount]) -> None:
        """Note what the bank listed, with its balance now, keeping what the ledger noted about
        each account (whether its history was read to the end)."""
        before = {a["id"]: a for a in connection.accounts}
        connection.accounts = [
            {
                "id": a.id,
                "number": a.number,
                "name": a.name,
                "currency": a.currency,
                "kind": a.kind,
                "ledger_balance": str(a.ledger_balance) if a.ledger_balance is not None else None,
                "read_to_end": before.get(a.id, {}).get("read_to_end", False),
                "read_back_to": before.get(a.id, {}).get("read_back_to"),
            }
            for a in found
        ]

    # --- connect, remove -------------------------------------------------------------------

    async def create(self, user_id: uuid.UUID, data: BankConnectionCreate) -> BankConnection:
        """Check the refresh token works (BML may replace it, so the connection is saved at once)
        and note the accounts it reaches. Raises `BankAuthError` when BML refuses the token."""
        async with bml.client() as http:
            tokens = await bml.refresh(http, data.device_id, data.refresh_token)
            return await self._connect(
                user_id,
                http,
                data.device_id,
                tokens,
                data.read_from,
                f"refresh token {_fingerprint(data.refresh_token)} -> "
                f"{_fingerprint(tokens.refresh_token)}",
            )

    async def _connect(
        self,
        user_id: uuid.UUID,
        http: httpx.AsyncClient,
        device_id: str,
        tokens: bml.Tokens,
        read_from: date | None,
        how: str,
    ) -> BankConnection:
        """Save a connection with tokens BML just gave (at once: they may be the only ones that
        work now), then note the accounts they reach."""
        connection = BankConnection(
            user_id=user_id,
            bank="bml",
            accounts=[],
            read_from=read_from,  # None: everything the bank keeps
        )
        self._save_tokens(connection, device_id, tokens)
        self.db.add(connection)
        await self.db.commit()
        logger.info(
            "connection %s: connected BML; access token good until %s; %s",
            connection.id,
            tokens.expires_at.isoformat(timespec="minutes"),
            how,
        )
        try:
            self.remember_accounts(connection, await bml.accounts(http, tokens.access_token))
        except (BankAuthError, BankUnavailableError) as exc:
            # connected all the same: the next read (or `list_accounts`) lists them again
            connection.last_error = str(exc)
        await self.db.flush()
        return connection

    async def list_accounts(self, user_id: uuid.UUID, connection_id: uuid.UUID) -> BankConnection:
        """Ask the bank again which accounts the sign-in reaches: when it could not say while
        connecting, or to pick up a new account, without reading the history as a read does.
        Raises `BankAuthError` (the
        connection is then `reconnect`) or `BankUnavailableError`."""
        connection = await self.get(user_id, connection_id, lock=True)
        async with bml.client() as http:
            token = await self.access_token(connection, http)
            found = await self.call(connection, bml.accounts(http, token))
        self.remember_accounts(connection, found)
        connection.status, connection.last_error = "ok", None  # the sign-in works after all
        await self.db.flush()
        return connection

    # --- connecting through BML's sign-in in the browser --------------------------------------

    @staticmethod
    def start_sign_in(user_id: uuid.UUID) -> tuple[str, str]:
        """BML's sign-in link, and a sealed note of what finishing it needs (the device id, the
        PKCE verifier, the state, whose it is and until when), so nothing is stored meanwhile."""
        sign_in = bml.start_sign_in()
        note = {
            "user": str(user_id),
            "device_id": sign_in.device_id,
            "verifier": sign_in.verifier,
            "state": sign_in.state,
            "until": (datetime.now(UTC) + SIGN_IN_FOR).isoformat(),
        }
        return sign_in.url, encrypt_secret(json.dumps(note))

    async def finish_sign_in(self, user_id: uuid.UUID, data: BmlSignInFinish) -> BankConnection:
        """Swap the code in the address BML's sign-in ended on for tokens, and connect with them
        (as `create`). Raises `BankAuthError` for a sign-in that ran out, another's, or a code BML
        refuses."""
        opened = decrypt_secret(data.link)
        note = json.loads(opened) if opened else None
        if (
            not note
            or note.get("user") != str(user_id)
            or datetime.fromisoformat(note["until"]) < datetime.now(UTC)
        ):
            raise BankAuthError("This sign-in has run out: start again")
        code = bml.code_from(data.address, note["state"])
        async with bml.client() as http:
            tokens = await bml.exchange_code(http, note["device_id"], note["verifier"], code)
            # kept as they are: the code worked once, so a refresh failing now must not lose them
            return await self._connect(
                user_id,
                http,
                note["device_id"],
                tokens,
                data.read_from,
                f"signed in through BML; refresh token {_fingerprint(tokens.refresh_token)}",
            )

    async def delete(self, user_id: uuid.UUID, connection_id: uuid.UUID) -> None:
        await self.db.delete(await self.get(user_id, connection_id))
        await self.db.flush()

    # --- linking a bank account to a Maalu account -------------------------------------------

    async def linkable_accounts(self, user_id: uuid.UUID) -> list[Account]:
        """The user's accounts a bank account can belong to: linked, or with a number."""
        return list(
            (
                await self.db.scalars(
                    select(Account).where(
                        Account.user_id == user_id,
                        or_(Account.account_number.is_not(None), Account.linked_ref.is_not(None)),
                    )
                )
            ).all()
        )

    @staticmethod
    def linked_to(accounts: list[Account], bank: str, remote_id: str) -> Account | None:
        return next(
            (a for a in accounts if (a.linked_bank, a.linked_ref) == (bank, remote_id)), None
        )

    @staticmethod
    def _remote(connection: BankConnection, number: str) -> dict:
        wanted = _number(number)
        remote = next(
            (r for r in connection.accounts if wanted and _number(r["number"]) == wanted), None
        )
        if remote is None or remote["kind"] != "casa":
            raise BankFetchError(
                f"{number} is not a current or savings account this {connection.bank.upper()} "
                "sign-in reaches"
            )
        return remote

    async def link(
        self, user_id: uuid.UUID, connection_id: uuid.UUID, data: BankLink
    ) -> BankConnection:
        """Link a bank account to a Maalu account (or one made for it): from `since` on (None:
        everything the bank has), its rows become the account's transactions by themselves
        (`BankLedgerService.import_linked`). Linking again moves the day. The connection is
        locked as a read locks it, so a read in progress finishes first, and the account too, so
        two links to it at once cannot both pass the checks below."""
        connection = await self.get(user_id, connection_id, lock=True)
        remote = self._remote(connection, data.number)
        if data.account_id is None:
            account = await self._account_for(user_id, connection, remote)
        else:
            account = await self.db.scalar(
                select(Account)
                .where(Account.id == data.account_id, Account.user_id == user_id)
                .with_for_update()
            )
        if account is None:
            raise AccountNotFoundError
        bank = connection.bank.upper()
        if account.archived_at is not None:
            raise TransactionRuleError(f'"{account.name}" is archived. Unarchive it to link it')
        if account.currency != remote["currency"]:
            raise TransactionRuleError(
                f'"{account.name}" is in {account.currency} and {bank} {remote["number"]} is in '
                f"{remote['currency']}: link an account in the same currency"
            )
        if account.linked_ref is not None and (account.linked_bank, account.linked_ref) != (
            connection.bank,
            remote["id"],
        ):
            raise TransactionRuleError(
                f'"{account.name}" is linked to another bank account. Unlink it first'
            )
        taken = self.linked_to(await self.linkable_accounts(user_id), connection.bank, remote["id"])
        if taken is not None and taken.id != account.id:
            raise TransactionRuleError(
                f'{bank} {remote["number"]} is linked to "{taken.name}". Unlink it first'
            )
        account.linked_bank, account.linked_ref = connection.bank, remote["id"]
        account.linked_since = data.since
        # what the ledger already holds for it belongs to the account now, but a row that is a
        # transaction already (in the account linked before) stays with it
        await self.db.execute(
            update(BankEntry)
            .where(
                BankEntry.user_id == user_id,
                BankEntry.bank == connection.bank,
                BankEntry.remote_account_id == remote["id"],
                BankEntry.transaction_id.is_(None),
            )
            .values(account_id=account.id)
        )
        await self.db.flush()
        return connection

    async def _account_for(
        self, user_id: uuid.UUID, connection: BankConnection, remote: dict
    ) -> Account:
        """The account with the bank account's number, or a new one made from what the bank
        says: a bank account named after the bank and the number's last four digits (BML lists
        the holder's name, not the product), at 0 (the import starts it where the bank's history
        starts). In another currency it follows the market rate; when none can be had today it
        is not made, as a rate would only be guessed."""
        number = _number(remote["number"])
        found = next(
            (a for a in await self.linkable_accounts(user_id) if a.account_number == number), None
        )
        if found is not None:
            return found
        accounts = AccountService(self.db)
        base = await accounts._base_currency(user_id)
        rate = None
        if remote["currency"] != base:
            try:
                market = await market_rate(self.db, remote["currency"], base, date.today())
            except MarketRateUnavailableError:
                market = None
            if market is None:
                raise TransactionRuleError(
                    f"Maalu could not get today's {remote['currency']} rate, so it cannot make "
                    "the account: add it yourself with its rate, then link it"
                )
            rate = market.rate
        bank = connection.bank.upper()
        return await accounts.create(
            user_id,
            AccountCreate(
                group=AccountGroup.ACCOUNTS,
                name=f"{bank} {remote['number'][-4:]}",
                currency=remote["currency"],
                exchange_rate=rate,
                auto_rate=rate is not None,
                bank=bank,
                account_number=remote["number"],
            ),
        )

    async def unlink(self, user_id: uuid.UUID, connection_id: uuid.UUID, number: str):
        """End a link: the account's transactions and the ledger stay, new rows wait for review.
        Locked as a read locks the connection: a read in progress imports first, not after."""
        connection = await self.get(user_id, connection_id, lock=True)
        remote = self._remote(connection, number)
        account = self.linked_to(
            await self.linkable_accounts(user_id), connection.bank, remote["id"]
        )
        if account is not None:
            account.linked_bank = account.linked_ref = account.linked_since = None
            await self.db.flush()
        return connection

    async def unlink_account(self, user_id: uuid.UUID, account_id: uuid.UUID) -> bool:
        """End an account's link from the account itself, with or without a connection that still
        reaches its bank account (one removed, or a backup restored without connections, which
        hold no sign-in): its transactions and the ledger stay, and it is the user's again. False
        when there is no such account of the user's."""
        account = await self.db.scalar(
            select(Account)
            .where(Account.id == account_id, Account.user_id == user_id)
            .with_for_update()
        )
        if account is None:
            return False
        account.linked_bank = account.linked_ref = account.linked_since = None
        await self.db.flush()
        return True

    async def set_read_from(
        self, user_id: uuid.UUID, connection_id: uuid.UUID, read_from: date | None
    ) -> BankConnection:
        """Move the day the ledger reads back to (None: everything the bank keeps). An earlier day
        is read on the next read."""
        connection = await self.get(user_id, connection_id)
        connection.read_from = read_from
        await self.db.flush()
        return connection
