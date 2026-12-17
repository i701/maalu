"""Bank of Maldives: accounts and history through BML's mobile API, read with a refresh token.

The protocol is BML's own app's (reverse-engineered; there is no official API). Signing in with the
password and an authenticator code happens once, outside Maalu, on BML's own website: `just
bml-link` (`app/banks/bml_link.py`) turns that browser sign-in into a `Device-ID` and refresh token.
Maalu keeps only those two. A refresh token gives an access token (BML says for 21 days, not the
hour Thijooree's notes give) and comes back replaced, so the caller must save the new one before
using the access token.

With only these, Maalu can read but not move money: a transfer needs an authenticator code too.
"""

import asyncio
import base64
import hashlib
import logging
import re
import secrets
import weakref
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any
from urllib.parse import parse_qs, urlencode, urlparse

import httpx

from app.banks import BankAuthError, BankUnavailableError, log_calls
from app.enums import TransactionType
from app.statements import StatementRow, _clean, _method

logger = logging.getLogger("maalu.banks.bml")

BASE_URL = "https://www.bankofmaldives.com.mv/internetbanking"
CLIENT_ID = "98C83590-513F-4716-B02B-EC68B7D9E7E7"
APP_VERSION = "2.1.44.348"
# The app's own user agent for the API, and a browser's for the token endpoint, as BML's app sends.
# `bml_link` sends the same app user agent when it makes the token.
APP_USER_AGENT = "bml-mobile-banking/348 (Google; Android 14; Pixel 8)"
WEB_USER_AGENT = "Mozilla/5.0 (Android 14; Mobile; rv:150.0) Gecko/150.0 Firefox/150.0"
PROFILE = "bml-live"  # the import batch's profile for rows fetched this way

# Tests swap this for an httpx.MockTransport; None is the real network.
_transport: httpx.AsyncBaseTransport | None = None
# BML allows 60 API calls a minute and says how many are left (`x-ratelimit-remaining`). Past that
# it does not answer 429 but 500 "Something went wrong" with no Retry-After (seen on a real
# account at page 60 of a first fetch). So a client that has used them up waits a minute before
# its next call, and a 500 when none may be left is waited out and tried once more. Tests replace
# the sleep.
_sleep = asyncio.sleep
LIMIT_WAIT_SECONDS = 60
_calls_left: weakref.WeakKeyDictionary[httpx.AsyncClient, int] = weakref.WeakKeyDictionary()

# When it happened, as BML writes it inside a row (all seen on a real account): a date and time,
# "16-05-2026 15-10-25" (transfers, newer Favara rows) or "2026-11-11 15-43-27" (ATM); else the
# Favara payment id, which starts with the moment it was sent ("MADVIPS20260515000806..." on a row
# BML booked two days later); else the date alone: a purchase's narrative1 is "14-05-2026 678443",
# and those six digits are a card code, not a time (67:84 is no time of day).
_MOMENTS = (
    re.compile(r"(?P<d>\d{2})-(?P<mo>\d{2})-(?P<y>\d{4}) (?P<h>\d{2})-(?P<mi>\d{2})-(?P<s>\d{2})"),
    re.compile(r"(?P<y>\d{4})-(?P<mo>\d{2})-(?P<d>\d{2}) (?P<h>\d{2})-(?P<mi>\d{2})-(?P<s>\d{2})"),
)
_IPS_ID = re.compile(
    r"^MA[A-Z]*IPS(?P<y>\d{4})(?P<mo>\d{2})(?P<d>\d{2})(?P<h>\d{2})(?P<mi>\d{2})(?P<s>\d{2})"
)
_DATE_ONLY = re.compile(r"^(?P<d>\d{2})-(?P<mo>\d{2})-(?P<y>\d{4})\b")
# Favara's other side, "MIB - ALI.AHMED": in narrative1, or narrative2 on older rows.
_BANK_AND_NAME = re.compile(r"^(?P<bank>[A-Z]{2,6}) - (?P<name>\S.*)$")
_ACCOUNT_NUMBER = re.compile(r"^\d{10,20}$")
# A card purchase's place: town (or a phone or website), country twice, the day: "HULHUMALE MV MV
# 261210", "4029357733 US US 260227"; the town is cut short, so it can run into the country.
_CARD_PLACE = re.compile(r"^(?P<town>.*?)\s*(?P<country>[A-Z]{2})\s+[A-Z]{2}\s+\d{6}$")
_TOWN = re.compile(r"[A-Za-z][A-Za-z ]*")
_CHANNELS = frozenset({"internet banking", "mobile banking"})


# Where BML sends the browser after its sign-in: its own app's address, which a page of ours cannot
# catch, so the address is pasted back (it may show a 404; that is fine).
REDIRECT_URI = "https://app.bankofmaldives.com.mv/oauth/mobile-callback"


@dataclass(frozen=True)
class Tokens:
    access_token: str
    refresh_token: str
    expires_at: datetime


@dataclass(frozen=True)
class RemoteAccount:
    id: str  # BML's own id for it, what history is asked by
    number: str  # the account or card number as BML shows it
    name: str
    currency: str
    kind: str  # "casa" (current or savings), "card" or "loan"
    ledger_balance: Decimal | None


def client() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        base_url=BASE_URL,
        timeout=30,
        transport=_transport,
        follow_redirects=False,
        event_hooks=log_calls("bml"),
    )


def _json(response: httpx.Response) -> Any:
    try:
        return response.json()
    except ValueError:
        # a Cloudflare challenge or BML's own error page, served as HTML
        raise BankUnavailableError(
            "BML answered with a web page instead of data. It may be blocking requests from "
            "this server; try again later"
        ) from None


async def refresh(http: httpx.AsyncClient, device_id: str, refresh_token: str) -> Tokens:
    """A new access token (and maybe a new refresh token) from the refresh token."""
    form = {
        "grant_type": "refresh_token",
        "refresh_token": refresh_token,
        "client_id": CLIENT_ID,
        "Device-ID": device_id,
        "User-Agent": APP_USER_AGENT,
        "x-app-version": APP_VERSION,
    }
    try:
        response = await http.post(
            "/oauth/token", data=form, headers={"User-Agent": WEB_USER_AGENT}
        )
    except httpx.HTTPError as exc:
        logger.warning("BML token refresh failed (%s: %s)", type(exc).__name__, exc)
        raise BankUnavailableError("Could not reach BML. Try again later") from exc
    if response.status_code >= 500:
        raise BankUnavailableError(f"BML answered with an error ({response.status_code})")
    body = _json(response)
    access = body.get("access_token") if isinstance(body, dict) else None
    if not access:
        raise BankAuthError(
            "BML did not accept the refresh token. Get a new one and connect BML again"
        )
    expires_in = int(body.get("expires_in") or 3600)
    return Tokens(
        access_token=access,
        # BML may hand back a new refresh token; the old one may then stop working
        refresh_token=body.get("refresh_token") or refresh_token,
        expires_at=datetime.now(UTC) + timedelta(seconds=expires_in),
    )


async def _get(http: httpx.AsyncClient, access_token: str, path: str) -> dict:
    headers = {
        # without it a failing route answers with BML's HTML page under HTTP 200
        "accept": "application/json",
        "x-app-version": APP_VERSION,
        "user-agent": APP_USER_AGENT,
        "authorization": f"Bearer {access_token}",
    }
    for attempt in (1, 2):
        if _calls_left.get(http) == 0:
            logger.info("BML's 60 calls a minute are used up: waiting %d s", LIMIT_WAIT_SECONDS)
            await _sleep(LIMIT_WAIT_SECONDS)
            _calls_left.pop(http, None)
        try:
            response = await http.get(path, headers=headers)
        except httpx.HTTPError as exc:
            logger.warning("BML request failed (%s: %s)", type(exc).__name__, exc)
            raise BankUnavailableError("Could not reach BML. Try again later") from exc
        left = response.headers.get("x-ratelimit-remaining", "")
        if left.isdigit():
            _calls_left[http] = int(left)
        # a 429 (with a count or without), or BML's 500 for a used-up limit, which comes with no
        # count (when the count left was 0 or 1, or not known yet); a 500 with a count is an error
        limited = response.status_code == 429 or (
            response.status_code >= 500 and not left.isdigit() and _calls_left.get(http, 0) <= 1
        )
        if not limited or attempt == 2:
            break
        _calls_left[http] = 0  # wait a minute, then the one more try
    if response.status_code == 429:
        raise BankUnavailableError("BML is limiting requests. Wait a minute and fetch again")
    if response.status_code in (401, 419):
        raise BankAuthError("BML ended the session. Get a new refresh token and connect BML again")
    if response.status_code >= 500:
        raise BankUnavailableError(f"BML answered with an error ({response.status_code})")
    body = _json(response)
    if isinstance(body, dict) and body.get("message") == "No records found":
        return {"success": True, "payload": []}  # how BML says a list is empty
    if not isinstance(body, dict) or not body.get("success"):
        message = body.get("message") if isinstance(body, dict) else None
        raise BankUnavailableError(f"BML said no: {message}" if message else "BML said no")
    return body


def _decimal(value: Any) -> Decimal | None:
    try:
        return Decimal(str(value)) if value is not None else None
    except InvalidOperation:
        return None


async def accounts(http: httpx.AsyncClient, access_token: str) -> list[RemoteAccount]:
    """Every account, card and loan of the profile the token belongs to."""
    body = await _get(http, access_token, "/api/mobile/dashboard")
    found = []
    for item in (body.get("payload") or {}).get("dashboard") or []:
        kind = str(item.get("account_type", "")).strip().lower()
        found.append(
            RemoteAccount(
                id=str(item.get("id", "")),
                number=str(item.get("account", "")).strip(),
                name=(item.get("alias") or item.get("product") or "").strip(),
                currency=str(item.get("currency") or "MVR"),
                kind=kind if kind in ("casa", "card", "loan") else kind or "other",
                ledger_balance=_decimal(item.get("ledgerBalance")),
            )
        )
    return found


async def history_page(
    http: httpx.AsyncClient, access_token: str, account_id: str, page: int
) -> tuple[list[dict], int]:
    """One page of a current or savings account's history, newest first, and how many pages
    there are."""
    body = await _get(http, access_token, f"/api/mobile/account/{account_id}/history/{page}")
    payload = body.get("payload") or {}
    return list(payload.get("history") or []), int(payload.get("totalPages") or 0)


@dataclass(frozen=True)
class Hold:
    """An amount BML is holding on an account (a card payment not yet booked)."""

    id: str
    day: date
    amount: Decimal  # positive; always money going out
    description: str


async def today(http: httpx.AsyncClient, access_token: str, account_id: str) -> list[dict]:
    """Today's rows of a current or savings account, at once. The history lists a row only once
    BML has settled it, hours later or the next day; this list (`history/today`, which BML's own
    app and the i701bmlbot read, not in Thijooree's notes) has it as soon as it happens, in the
    same shape: the same fields and an id like the settled row's (`FT263517Z2R1\\MV2`; seen on a
    real account, 2026-12-17). An empty list may come as "No records found", read as none."""
    body = await _get(http, access_token, f"/api/mobile/account/{account_id}/history/today")
    payload = body.get("payload") or {}
    return list(payload.get("history") or []) if isinstance(payload, dict) else []


async def holds(
    http: httpx.AsyncClient, access_token: str, account_id: str
) -> tuple[list[Hold], set[str] | None]:
    """What BML is holding on a current or savings account, and the id of every hold it listed
    (None when one came without an id, so a hold missing from the list may still be there). The
    fields are Thijooree's (`LockedID`, `FromDate`, `LockedAmount`, `Description`); none has been
    seen on a real account yet, so one that cannot be read is skipped rather than failing the
    read, and its id still counts as listed, so it is not taken for released."""
    body = await _get(http, access_token, f"/api/mobile/history/pending/{account_id}")
    found = []
    listed: set[str] | None = set()
    for item in body.get("payload") or []:
        if not item.get("LockedID"):
            listed = None
        elif listed is not None:
            listed.add(str(item["LockedID"]))
        amount = _decimal(item.get("LockedAmount"))
        try:
            day = date.fromisoformat(str(item.get("FromDate") or "")[:10])
        except ValueError:
            day = None
        if not amount or day is None or not item.get("LockedID"):
            logger.warning("skipped a hold Maalu cannot read: %s", sorted(item))
            continue
        found.append(
            Hold(
                id=str(item["LockedID"]),
                day=day,
                amount=abs(amount),
                description=_clean(str(item.get("Description") or "")),
            )
        )
    return found, listed


def _moment(match: re.Match[str] | None, with_time: bool = True) -> tuple[date, time | None] | None:
    if match is None:
        return None
    g = {k: int(v) for k, v in match.groupdict().items()}
    try:
        day = date(g["y"], g["mo"], g["d"])
        return day, time(g["h"], g["mi"], g["s"]) if with_time else None
    except ValueError:
        return None


def _when(narratives: list[str], reference: str, booking: str) -> tuple[date, time | None]:
    """When it happened: a narrative's date and time, else a Favara payment id's, else the first
    narrative starting with a date (a purchase's day, often before BML books it), else the booking
    date."""
    found = (
        next((m for n in narratives for p in _MOMENTS if (m := _moment(p.search(n)))), None)
        or next((m for n in (*narratives, reference) if (m := _moment(_IPS_ID.match(n)))), None)
        or next((m for n in narratives if (m := _moment(_DATE_ONLY.match(n), False))), None)
    )
    if found:
        return found
    try:
        return date.fromisoformat(booking.strip()[:10]), None
    except ValueError:
        raise BankUnavailableError(
            f'BML sent a row with a date Maalu cannot read: "{booking}"'
        ) from None


def _is_name(text: str) -> bool:
    """Whether a narrative names someone, rather than being a time, a code or the channel."""
    return bool(
        text
        and text.lower() not in _CHANNELS
        and not any(p.search(text) for p in _MOMENTS)
        and not _DATE_ONLY.match(text)
        and not _IPS_ID.match(text)
        and not text.startswith("BLAZ")
    )


def _describe(kind: str, narratives: list[str]) -> tuple[str, str]:
    """Who the row was with (what the review finds vendors and accounts by) and its note: just the
    name, the shop and its town, or the ATM. The rest (codes, account numbers, the channel) stays in
    the ledger's raw row, which the transaction shows."""
    low = kind.lower()
    n1, n2, n3 = narratives[:3]
    if low.startswith("favara"):
        for n in narratives:
            if m := _BANK_AND_NAME.match(n):
                return _clean(n), f"{_clean(m['name'])} ({m['bank']})"
        number = next((n for n in narratives if _ACCOUNT_NUMBER.match(n)), "")
        side = "from" if "credit" in low else "to"
        return number, f"Favara {side} {number}" if number else kind
    if "purchase" in low:
        shop, where = _clean(n2), ""
        if m := _CARD_PLACE.match(n3):
            town = _clean(m["town"])
            where = town if _TOWN.fullmatch(town) else m["country"]
            where = "" if where == "MV" else where
        return shop, ", ".join(p for p in (shop, where) if p) or kind
    if "atm" in low:  # "ATM Withdrawal", "Cash Deposit-ATM"; narrative3 "SH.MAAUNGOODHOO ATM ..."
        place = _clean(n3.partition(" ATM")[0])
        label = kind.removesuffix("-ATM")
        return "", f"{label}, {place}" if place else label
    if "transfer" in low:  # the name in narrative2; a few odd rows put it in narrative1
        name = next((_clean(n) for n in (n2, n1, n3) if _is_name(n)), "")
        return name, name or kind
    return "", kind  # fees, a penalty: the kind says it, the raw row has the rest


def to_row(item: dict, *, key_by_balance: bool = True) -> StatementRow | None:
    """A history entry as a statement row, or None when nothing moved. Not `key_by_balance` for a
    row of the `today` list, whose balances BML works out afresh as rows arrive (seen on a real
    account, 2026-12-17: a 1.20 payment listed after 21.91, then after 6.91 once a later 15 came
    in): its key leaves the balance out, though the row still carries the one it was listed
    with."""
    amount = _decimal(item.get("amount"))
    if not amount:
        return None
    kind = str(item.get("description") or "").strip()
    narratives = [str(item.get(f"narrative{n}") or "").strip() for n in (1, 2, 3, 4)]
    bank_ref = str(item.get("reference") or "").strip()
    when = _when(narratives, bank_ref, str(item.get("bookingDate") or ""))
    who, note = _describe(kind, narratives)
    balance = _decimal(item.get("balance"))  # what the account held after it
    reference = row_key(item, amount, balance if key_by_balance else None)
    return StatementRow(
        date=when[0],
        time=when[1],
        type=TransactionType.INCOME if amount > 0 else TransactionType.EXPENSE,
        amount=abs(amount),
        counterparty=who,
        description=note,
        reference=reference[:100],
        kind=kind,
        payment_method=_method(kind),
        balance=balance,
    )


def row_key(item: dict, amount: Decimal, balance: Decimal | None) -> str:
    """What tells a history row apart, so reading it again finds it and never adds it twice.

    BML's row `id` alone does not: a reversal can share it with the row it reverses (seen on a real
    account: an ATM withdrawal of -50 and its +50 refund, one id). So the key is the id with the
    signed amount and the running balance after the row, which never change for a row. Without an
    id, the transfer reference, and failing that a digest of the whole row, stand in for it."""
    base = str(item.get("id") or "").strip() or str(item.get("reference") or "").strip()
    if not base:
        narratives = [str(item.get(f"narrative{n}") or "") for n in (1, 2, 3, 4)]
        raw = "|".join([str(item.get("bookingDate")), *narratives, str(item.get("description"))])
        base = "bml:" + hashlib.sha256(raw.encode()).hexdigest()[:24]
    after = format(balance, "f") if balance is not None else ""
    return f"{base}|{format(amount, 'f')}|{after}"[:100]


# --- signing in: BML's app's own PKCE flow, in the browser's BML session ------------------------


def _url64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


@dataclass(frozen=True)
class SignIn:
    """One sign-in started: open `url` in a browser signed in to BML Internet Banking; BML sends
    it on to `REDIRECT_URI` with a code, which `exchange_code` swaps for tokens with `verifier`."""

    device_id: str
    verifier: str
    state: str
    url: str


def start_sign_in() -> SignIn:
    device_id = secrets.token_hex(8)
    verifier = _url64(secrets.token_bytes(72))
    challenge = _url64(hashlib.sha256(verifier.encode()).digest())
    state = _url64(secrets.token_bytes(16))
    query = {
        "redirect_uri": REDIRECT_URI,
        "client_id": CLIENT_ID,
        "response_type": "code",
        "state": state,
        "nonce": _url64(secrets.token_bytes(12)),
        "code_challenge": challenge,
        "code_challenge_method": "S256",
        "Device-ID": device_id,
        "User-Agent": APP_USER_AGENT,
        "x-app-version": APP_VERSION,
    }
    return SignIn(device_id, verifier, state, f"{BASE_URL}/oauth/authorize?{urlencode(query)}")


def code_from(pasted: str, state: str | None = None) -> str:
    """The `code` in the address BML ended on, or the text itself when only the code was pasted.
    With `state`, an address carrying another sign-in's state is refused (`BankAuthError`)."""
    pasted = pasted.strip()
    try:
        query = parse_qs(urlparse(pasted).query)
    except ValueError:  # an address it cannot take apart (a stray "[" in it, say)
        raise BankAuthError("That address cannot be read: copy the whole address again") from None
    found = query.get("code")
    if not found:
        if "://" in pasted or "?" in pasted:
            raise BankAuthError("That address has no code from BML: copy the whole address again")
        return pasted
    if state is not None and query.get("state", [state])[0] != state:
        raise BankAuthError("That address is from another sign-in: start again")
    return found[0]


async def exchange_code(
    http: httpx.AsyncClient, device_id: str, verifier: str, code: str
) -> Tokens:
    """Swap the code from BML's sign-in for tokens. Raises `BankAuthError` when BML refuses it (it
    works once, and only for a few minutes), `BankUnavailableError` when BML cannot be reached or
    answers with an error of its own (not tried again: the code would be spent)."""
    try:
        response = await http.post(
            "/oauth/token",
            data={
                "Device-ID": device_id,
                "code": code,
                "grant_type": "authorization_code",
                "User-Agent": APP_USER_AGENT,
                "redirect_uri": REDIRECT_URI,
                "code_verifier": verifier,
                "client_id": CLIENT_ID,
                "x-app-version": APP_VERSION,
            },
            headers={"User-Agent": WEB_USER_AGENT},
        )
    except httpx.HTTPError as exc:
        logger.warning("BML code exchange failed (%s: %s)", type(exc).__name__, exc)
        raise BankUnavailableError("Could not reach BML. Try again later") from exc
    if response.status_code >= 500:
        raise BankUnavailableError(f"BML answered with an error ({response.status_code})")
    body = _json(response)
    if not isinstance(body, dict) or not body.get("refresh_token") or not body.get("access_token"):
        raise BankAuthError(
            "BML did not take that sign-in: the code works once and for a few minutes. Start again"
        )
    seconds = int(body.get("expires_in") or 3600)
    return Tokens(
        access_token=body["access_token"],
        refresh_token=body["refresh_token"],
        expires_at=datetime.now(UTC) + timedelta(seconds=seconds),
    )
