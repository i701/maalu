"""Bank connections against a fake BML (httpx.MockTransport): no request leaves the test. All
numbers, names and ids are made up."""

import base64
import hashlib
import json
import logging
import re
import uuid
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from app import jobs
from app.banks import BankUnavailableError, bml, log_calls
from app.enums import TransactionType
from app.models import Account, BankConnection, BankEntry, Transaction
from app.services.bank_connection import BankConnectionService
from app.services.bank_ledger import BankLedgerService
from app.services.imports import _matched_update
from app.two_factor import decrypt_secret, encrypt_secret
from asyncpg.pgproto import pgproto
from httpx import AsyncClient
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql.asyncpg import PGDialect_asyncpg

from tests.test_imports import commit, make_account, rows_from

URL = "/api/v1/bank-connections"
NUMBER = "7730000000001"
NUMBER2 = "7730000000002"  # a second current account, when the fake has one


def entry(id_, day, amount, kind="Transfer Debit", n1="", n2="ALI AHMED", reference=""):
    return {
        "id": id_,
        "bookingDate": day,
        "description": kind,
        "narrative1": n1,
        "narrative2": n2,
        "amount": amount,
        "currency": "MVR",
        "reference": reference,
    }


# newest first, as BML lists them; two pages
PAGES = [
    [
        entry("T4", "2026-12-14", -75, "Purchase", "14-12-2026 678443", "CAFE ONE"),
        entry("T3", "2026-12-12", 1000, "Transfer Credit", "12-12-2026 10-30-00", "SARA ZAHIR"),
    ],
    [
        entry("T2", "2026-12-05", -500, "Transfer Debit", "05-12-2026 15-10-25", reference="FT1"),
        entry("T1", "2026-12-01", -20, "Service Charge", "", ""),
    ],
]


class FakeBml:
    def __init__(self) -> None:
        self.refresh_tokens = {"good-1": "good-2", "good-2": "good-3"}
        self.devices = {"dev-1"}  # device ids BML made tokens for
        # BML's own sign-in: the one code it hands the browser, and the PKCE challenge it kept
        self.code: str | None = "code-1"
        self.challenge: str | None = None
        self.requests: list[str] = []
        # like BML: API calls left this minute, sent as x-ratelimit-remaining; when none are left
        # BML answers 500 "Something went wrong" with no count. None: no limit, no header.
        self.calls_left: int | None = None
        self.pages = [list(page) for page in PAGES]
        self.holds: list[dict] = []
        self.ledger_balance = 405.0  # what BML says the account holds
        self.second: list[dict] | None = None  # a second current account's history, if any
        self.second_currency = "MVR"
        self.today: list[dict] = []  # what happened today and is not settled yet
        self.dashboard_down = False  # BML's dashboard answering with its HTML page
        self.dashboard_refuses = False  # ... or with a 401
        self.holds_down = False  # the holds answering with an error
        self.token_service_down = False  # BML's /oauth/token not answering

    def __call__(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path.removeprefix("/internetbanking")
        self.requests.append(path)
        if path == "/oauth/token":
            if self.token_service_down:
                raise httpx.ConnectTimeout("timed out", request=request)
            form = dict(httpx.QueryParams(request.content.decode()))
            if form.get("grant_type") == "authorization_code":
                verifier = form.get("code_verifier", "").encode()
                challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier).digest())
                if (
                    form.get("code") != self.code
                    or challenge.rstrip(b"=").decode() != self.challenge
                ):
                    return httpx.Response(400, json={"error": "invalid_grant"})
                self.code = None  # it works once
                self.devices.add(form["Device-ID"])
                return httpx.Response(
                    200,
                    json={
                        "access_token": "acc-good-1",
                        "refresh_token": "good-1",
                        "expires_in": 3600,
                    },
                )
            new = self.refresh_tokens.pop(form.get("refresh_token", ""), None)
            if new is None or form.get("Device-ID") not in self.devices:
                return httpx.Response(401, json={"error": "invalid_grant"})
            return httpx.Response(
                200, json={"access_token": f"acc-{new}", "refresh_token": new, "expires_in": 3600}
            )
        if not request.headers.get("authorization", "").startswith("Bearer acc-"):
            return httpx.Response(401, json={"success": False})
        if self.calls_left == 0:
            return httpx.Response(500, json={"success": False, "message": "Something went wrong"})
        response = self.api(path)
        if self.calls_left is not None:
            self.calls_left -= 1
            response.headers["x-ratelimit-remaining"] = str(self.calls_left)
        return response

    def api(self, path: str) -> httpx.Response:
        if path == "/api/mobile/dashboard" and self.dashboard_down:
            return httpx.Response(200, text="<html>Something went wrong</html>")
        if path == "/api/mobile/dashboard" and self.dashboard_refuses:
            return httpx.Response(401, json={"success": False})
        if path == "/api/mobile/dashboard":
            dashboard = [
                {"id": "casa1", "account": NUMBER, "account_type": "CASA", "alias": "Main",
                 "currency": "MVR", "ledgerBalance": self.ledger_balance},
                {"id": "card1", "account": "4111XXXXXXXX2222", "account_type": "Card",
                 "product": "Visa Debit", "currency": "MVR"},
            ]  # fmt: skip
            if self.second is not None:
                savings = {"id": "casa2", "account": NUMBER2, "account_type": "CASA",
                           "alias": "Savings", "currency": self.second_currency,
                           "ledgerBalance": 0}  # fmt: skip
                dashboard.append(savings)
            return httpx.Response(200, json={"success": True, "payload": {"dashboard": dashboard}})
        if path.endswith("/history/today"):
            history = self.today if "/casa1/" in path else []
            return httpx.Response(200, json={"success": True, "payload": {"history": history}})
        if path.startswith("/api/mobile/account/casa1/history/"):
            page = int(path.rsplit("/", 1)[1])
            history = self.pages[page - 1] if page <= len(self.pages) else []
            payload = {"totalPages": len(self.pages), "history": history}
            return httpx.Response(200, json={"success": True, "payload": payload})
        if path.startswith("/api/mobile/account/casa2/history/"):
            payload = {"totalPages": 1, "history": self.second or []}
            return httpx.Response(200, json={"success": True, "payload": payload})
        if path == "/api/mobile/history/pending/casa2":
            return httpx.Response(200, json={"success": False, "message": "No records found"})
        if path == "/api/mobile/history/pending/casa1":
            if self.holds_down:  # (a 5xx would be waited out first, as a used-up limit)
                return httpx.Response(200, json={"success": False, "message": "Try later"})
            if not self.holds:  # how BML says the list is empty
                return httpx.Response(200, json={"success": False, "message": "No records found"})
            return httpx.Response(200, json={"success": True, "payload": self.holds})
        return httpx.Response(404)


@pytest.fixture
def fake_bml(monkeypatch) -> FakeBml:
    fake = FakeBml()
    monkeypatch.setattr(bml, "_transport", httpx.MockTransport(fake))
    return fake


READ_FROM = "2026-11-01"  # before every made-up row, whatever day the tests run


async def connect(client, auth, token="good-1", expect=201, read_from=READ_FROM) -> dict:
    body = {"bank": "bml", "device_id": "dev-1", "refresh_token": token, "read_from": read_from}
    resp = await client.post(URL, json=body, headers=auth)
    assert resp.status_code == expect, resp.text
    return resp.json()


async def read_now(client, auth, connection, expect=202) -> dict:
    """Read now: answered at once, the read runs after the response (and before the test's request
    returns). Returns the connection as listed after the read."""
    resp = await client.post(f"{URL}/{connection['id']}/read", headers=auth)
    assert resp.status_code == expect, resp.text
    return await listed(client, auth)


async def listed(client, auth) -> dict:
    return (await client.get(URL, headers=auth)).json()[0]


async def review(client, auth, connection, account, expect=200, **extra) -> dict:
    resp = await client.post(
        f"{URL}/{connection['id']}/preview",
        json={"account_id": account["id"], **extra},
        headers=auth,
    )
    assert resp.status_code == expect, resp.text
    return resp.json()


async def fetch(client, auth, connection, account, expect=200, **extra) -> dict:
    """Read the bank into the ledger, then review what waits."""
    await read_now(client, auth, connection)
    return await review(client, auth, connection, account, expect, **extra)


async def stored(client) -> BankConnection:
    async with client.session_factory() as db:
        return (await db.scalars(select(BankConnection))).one()


def bml_id(key: str) -> str:
    """The BML id part of a row's key (`id|signed amount|balance after`)."""
    return key.split("|")[0]


async def entries(client) -> dict[str, BankEntry]:
    """The ledger, by BML id (made-up ids are unique here)."""
    async with client.session_factory() as db:
        return {bml_id(e.external_id): e for e in (await db.scalars(select(BankEntry))).all()}


async def test_connecting_keeps_the_new_token_and_matches_accounts(
    client: AsyncClient, auth, fake_bml
):
    account = await make_account(client, auth, account_number=NUMBER)
    made = await connect(client, auth)
    assert (made["status"], made["read_from"]) == ("ok", READ_FROM)
    main, card = made["accounts"]
    assert (main["account_id"], main["can_fetch"]) == (account["id"], True)
    assert (card["account_id"], card["can_fetch"]) == (None, False)
    creds = json.loads(decrypt_secret((await stored(client)).credentials))
    assert creds["refresh_token"] == "good-2"  # BML replaced it: the new one is what is kept
    assert "good-1" not in (await stored(client)).credentials  # encrypted, not plain


async def test_a_refused_token_saves_nothing(client: AsyncClient, auth, fake_bml):
    resp = await connect(client, auth, token="wrong", expect=422)
    assert "refresh token" in resp["detail"]
    assert (await client.get(URL, headers=auth)).json() == []


async def test_reading_keeps_rows_in_the_ledger_and_the_review_shows_them(
    client: AsyncClient, auth, fake_bml
):
    account = await make_account(client, auth, account_number=NUMBER, opening_amount="0")
    connection = await connect(client, auth)
    after = await read_now(client, auth, connection)
    assert after["accounts"][0]["waiting"] == 4
    assert after["last_fetched_at"] is not None
    kept = await entries(client)
    assert {
        k: (e.kind, e.status, e.account_id is not None) for k, e in kept.items()
    } == dict.fromkeys(("T1", "T2", "T3", "T4"), ("booked", "new", True))
    data = await review(client, auth, connection, account)
    assert data["profile"] == "bml-live"
    assert [bml_id(r["reference"]) for r in data["rows"]] == [
        "T1",
        "T2",
        "T3",
        "T4",
    ]  # oldest first
    purchase = data["rows"][-1]
    assert (purchase["time"], purchase["payment_method"]) == (None, "debit_card")
    assert Decimal(data["closing_balance"]) == Decimal("405")
    assert data["balance_matches"] is True  # 0 - 20 - 500 + 1000 - 75 is what BML holds
    fake_bml.requests.clear()
    await review(client, auth, connection, account)
    assert fake_bml.requests == []  # the review reads the ledger, not the bank


async def test_an_empty_account_is_offered_the_banks_opening_balance(
    client: AsyncClient, auth, fake_bml
):
    # BML holds 455.70 now; the four rows moved 405.00, so the account held 50.70 before them
    fake_bml.ledger_balance = 455.7
    account = await make_account(client, auth, account_number=NUMBER, opening_amount="0")
    connection = await connect(client, auth)
    data = await fetch(client, auth, connection, account)
    assert data["balance_matches"] is False  # from 0.00, as the account was made
    assert Decimal(data["opening_suggestion"]) == Decimal("50.7")
    assert Decimal(data["balance_after_opening"]) == Decimal("455.7")
    assert data["opening_matches"] is True
    await commit(client, auth, account, rows_from(data), profile="bml-live", opening_amount="50.70")
    now = (await client.get(f"/api/v1/accounts/{account['id']}", headers=auth)).json()
    assert Decimal(now["balance"]) == Decimal("455.7")  # what BML holds
    # an account with transactions is not offered one, and refuses one
    fake_bml.pages[0].insert(0, entry("T5", "2026-12-15", -5.7))
    fake_bml.ledger_balance = 450.0
    again = await fetch(client, auth, connection, account)
    assert again["opening_suggestion"] is None
    assert again["balance_matches"] is True
    resp = await commit(
        client, auth, account, rows_from(again), expect=422, profile="bml-live", opening_amount="1"
    )
    assert "already has transactions" in resp["detail"]


async def test_importing_matches_rows_and_left_out_ones_are_ignored(
    client: AsyncClient, auth, fake_bml
):
    account = await make_account(client, auth, account_number=NUMBER)
    connection = await connect(client, auth)
    data = await fetch(client, auth, connection, account)
    rows = rows_from(data)
    rows[0]["skip"] = True  # T1 left out
    await commit(client, auth, account, rows, profile="bml-live")
    kept = await entries(client)
    assert kept["T1"].status == "ignored"
    assert {kept[k].status for k in ("T2", "T3", "T4")} == {"matched"}
    assert all(kept[k].transaction_id for k in ("T2", "T3", "T4"))
    assert (await review(client, auth, connection, account))["rows"] == []
    again = await read_now(client, auth, connection)
    assert again["accounts"][0]["waiting"] == 0
    assert len(await entries(client)) == 4  # read again, nothing added


async def test_an_imported_transaction_shows_what_the_bank_sent(
    client: AsyncClient, auth, signup, fake_bml
):
    account = await make_account(client, auth, account_number=NUMBER)
    connection = await connect(client, auth)
    await commit(
        client, auth, account, rows_from(await fetch(client, auth, connection, account)),
        profile="bml-live",
    )  # fmt: skip
    t2 = (await entries(client))["T2"].transaction_id
    resp = await client.get(f"{URL}/transactions/{t2}", headers=auth)
    assert resp.status_code == 200, resp.text
    assert resp.json()["bank"] == "bml"
    assert resp.json()["raw"]["reference"] == "FT1"  # BML's fields as it sent them
    assert (
        await client.get(f"{URL}/transactions/{t2}", headers=await signup("bob@x.com"))
    ).json() is None
    hand = await client.post(
        "/api/v1/transactions",
        json={"type": "expense", "amount": "5", "category": "Food", "account_id": account["id"],
              "transaction_date": "2026-12-15", "payment_method": "cash"},
        headers=auth,
    )  # fmt: skip
    assert (
        await client.get(f"{URL}/transactions/{hand.json()['id']}", headers=auth)
    ).json() is None


# --- linked accounts: rows import themselves ---------------------------------------------------


async def link(client, auth, connection, account, since="2026-12-06", number=NUMBER, expect=200):
    resp = await client.post(
        f"{URL}/{connection['id']}/link",
        json={"number": number, "account_id": account["id"] if account else None, "since": since},
        headers=auth,
    )
    assert resp.status_code == expect, resp.text
    return resp.json()


async def transactions_of(client, auth, account, **params) -> list[dict]:
    resp = await client.get(
        "/api/v1/transactions", params={"account_id": account["id"], **params}, headers=auth
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


async def test_linking_imports_rows_from_its_day_and_earlier_ones_wait(
    client: AsyncClient, auth, fake_bml
):
    account = await make_account(client, auth, account_number=NUMBER)
    connection = await connect(client, auth)
    await read_now(client, auth, connection)
    linked = (await link(client, auth, connection, account, since="2026-12-06"))["accounts"][0]
    assert (linked["account_id"], linked["linked_since"]) == (account["id"], "2026-12-06")
    assert linked["waiting"] == 2  # T1 and T2 are from before the link: for the review
    made = await transactions_of(client, auth, account)
    assert sorted(t["description"] for t in made) == ["CAFE ONE", "SARA ZAHIR"]  # T3, T4
    kept = await entries(client)
    assert {kept[k].status for k in ("T3", "T4")} == {"matched"}
    assert {kept[k].status for k in ("T1", "T2")} == {"new"}
    batches = (await client.get("/api/v1/imports", headers=auth)).json()
    assert [b["filename"].endswith("(linked)") for b in batches] == [True]  # one undoable batch


async def test_an_empty_account_linked_from_the_start_matches_the_bank(
    client: AsyncClient, auth, fake_bml
):
    fake_bml.ledger_balance = 405.70  # the rows add up to 405.00: it held 0.70 before them
    account = await make_account(client, auth, account_number=NUMBER, opening_amount="0")
    connection = await connect(client, auth)
    await read_now(client, auth, connection)
    await link(client, auth, connection, account, since=READ_FROM)
    after = (await client.get(f"/api/v1/accounts/{account['id']}", headers=auth)).json()
    assert (Decimal(after["opening_amount"]), Decimal(after["balance"])) == (
        Decimal("0.70"),
        Decimal("405.70"),
    )


async def test_linking_without_an_account_makes_one_from_the_bank(
    client: AsyncClient, auth, fake_bml
):
    fake_bml.ledger_balance = 405.70
    connection = await connect(client, auth)
    await read_now(client, auth, connection)
    listed_after = (await link(client, auth, connection, None, since=None))["accounts"][0]
    assert (listed_after["linked"], listed_after["linked_since"]) == (True, None)  # everything
    made = (await client.get(f"/api/v1/accounts/{listed_after['account_id']}", headers=auth)).json()
    assert (made["name"], made["bank"], made["account_number"], made["currency"]) == (
        "BML 0001", "BML", NUMBER, "MVR"
    )  # fmt: skip
    assert (Decimal(made["opening_amount"]), Decimal(made["balance"])) == (
        Decimal("0.70"),
        Decimal("405.70"),  # BML's balance: the whole year came in
    )
    again = (await link(client, auth, connection, None, since=None))["accounts"][0]
    assert again["account_id"] == made["id"]  # the account with its number, not another one


async def test_the_opening_comes_from_the_running_balance_not_the_balance_now(
    client: AsyncClient, auth, fake_bml
):
    # seen on a real account: BML's balance already counted 24.76 its history listed in no row
    fake_bml.pages = [
        [
            {**entry("B3", "2026-12-14", -20, n1="14-12-2026 10-00-00"), "balance": 80.70},
            {**entry("B2", "2026-12-14", 50, "Transfer Credit", "14-12-2026 09-00-00"),
             "balance": 100.70},
            {**entry("B1", "2026-12-10", 50, "Transfer Credit", "10-12-2026 09-00-00"),
             "balance": 50.70},
        ]
    ]  # fmt: skip
    fake_bml.ledger_balance = 55.94
    account = await make_account(client, auth, account_number=NUMBER, opening_amount="0")
    connection = await connect(client, auth)
    data = await fetch(client, auth, connection, account)
    assert (Decimal(data["opening_balance"]), Decimal(data["closing_balance"])) == (
        Decimal("0.70"),  # before B1: 50.70 less its 50
        Decimal("80.70"),  # after B3, the last row of its day
    )
    assert data["opening_matches"] is True
    await link(client, auth, connection, account, since=None)
    after = (await client.get(f"/api/v1/accounts/{account['id']}", headers=auth)).json()
    assert Decimal(after["balance"]) == Decimal("80.70")  # the 24.76 comes in with its row


async def test_a_foreign_currency_account_imports_at_its_own_rate(
    client: AsyncClient, auth, fake_bml
):
    # seen on a real account: every row of a USD account failed, as a row in another currency
    # than the base one needs a rate and the import sent none
    fake_bml.second = [entry("U1", "2026-12-10", -2.75, "Purchase", "08-12-2026 1", "SHOP")]
    fake_bml.second_currency = "USD"
    dollars = await make_account(
        client, auth, name="Dollars", currency="USD", exchange_rate="15.42", account_number=NUMBER2
    )
    connection = await connect(client, auth)
    await read_now(client, auth, connection)
    await link(client, auth, connection, dollars, since=None, number=NUMBER2)
    [made] = await transactions_of(client, auth, dollars)
    assert (made["currency"], Decimal(made["exchange_rate"]), Decimal(made["base_amount"])) == (
        "USD",
        Decimal("15.42"),
        Decimal("42.405"),  # 2.75 at the account's rate
    )


def today_row(id_="FT1\\MV2", reference="FT1\\MV2", balance=403.8):
    """A Favara payment of 1.20 made today, as BML's `today` list has it before it settles."""
    return {
        **entry(id_, "2026-12-15", -1.2, "Favara Debit", "MIB - ALI", "90100000000001000",
                reference=reference),
        "narrative3": "15-12-2026 09-41-07",
        "balance": balance,
    }  # fmt: skip


async def test_todays_rows_come_in_before_bml_settles_them(client: AsyncClient, auth, fake_bml):
    account = await make_account(client, auth, account_number=NUMBER)
    connection = await connect(client, auth)
    await link(client, auth, connection, account, since=None)
    fake_bml.today = [today_row()]
    await read_now(client, auth, connection)
    kept = (await entries(client))["FT1\\MV2"]
    assert (kept.state, kept.status) == ("today", "matched")
    made = await transactions_of(client, auth, account)
    assert any(t["description"] == "ALI (MIB)" and t["bank_held"] for t in made)
    # BML settles it: its history lists it, with the same id, and its own reference
    fake_bml.today = []
    fake_bml.pages[0].insert(0, today_row(reference="MALBIPS20261215094106ABC"))
    await read_now(client, auth, connection)
    kept = (await entries(client))["FT1\\MV2"]
    assert (kept.state, kept.raw["reference"]) == ("booked", "MALBIPS20261215094106ABC")
    assert len(await transactions_of(client, auth, account)) == len(made)  # nothing twice


async def test_a_todays_row_listed_with_another_balance_is_still_one_row(
    client: AsyncClient, auth, fake_bml
):
    # seen on a real account: BML's today list worked the 1.20's balance out again (21.91, then
    # 6.91) once a later 15 came in, though it is the one payment
    account = await make_account(client, auth, account_number=NUMBER)
    connection = await connect(client, auth)
    await link(client, auth, connection, account, since=None)
    fake_bml.today = [today_row(balance=21.91)]
    await read_now(client, auth, connection)
    later = {**today_row("FT2\\B26", reference="FT2\\B26", balance=8.11), "amount": -15}
    fake_bml.today = [later, today_row(balance=6.91)]
    await read_now(client, auth, connection)
    # settled: the history lists it, while the today list still does too
    fake_bml.pages[0].insert(0, today_row(reference="MALBIPS1", balance=21.91))
    await read_now(client, auth, connection)
    async with client.session_factory() as db:
        kept = (
            await db.scalars(select(BankEntry).where(BankEntry.external_id.startswith("FT1")))
        ).all()
    assert [(e.state, e.raw["reference"]) for e in kept] == [("booked", "MALBIPS1")]
    made = await transactions_of(client, auth, account)
    assert [Decimal(t["amount"]) for t in made].count(Decimal("1.2")) == 1


async def test_a_settled_row_with_another_id_takes_the_place_of_todays(
    client: AsyncClient, auth, fake_bml
):
    account = await make_account(client, auth, account_number=NUMBER)
    connection = await connect(client, auth)
    await link(client, auth, connection, account, since=None)
    fake_bml.today = [today_row()]
    await read_now(client, auth, connection)
    count = len(await transactions_of(client, auth, account))
    fake_bml.today = []
    fake_bml.pages[0].insert(0, today_row(id_="FT1\\MV9", reference="MALBIPS2026121509"))
    await read_now(client, auth, connection)
    kept = await entries(client)
    assert "FT1\\MV2" not in kept  # the same row, re-keyed
    assert kept["FT1\\MV9"].state == "booked"
    assert len(await transactions_of(client, auth, account)) == count
    async with client.session_factory() as db:
        refs = (await db.scalars(select(Transaction.import_ref))).all()
    assert any(r and r.startswith("FT1\\MV9|") for r in refs)  # the transaction follows


async def test_a_linked_account_takes_each_reads_new_rows(client: AsyncClient, auth, fake_bml):
    account = await make_account(client, auth, account_number=NUMBER)
    connection = await connect(client, auth)
    await link(client, auth, connection, account, since="2026-12-01")  # nothing read yet
    assert await transactions_of(client, auth, account) == []
    await read_now(client, auth, connection)
    assert len(await transactions_of(client, auth, account)) == 4
    fake_bml.pages[0].insert(
        0, entry("T5", "2026-12-15", -30, "Transfer Debit", "15-12-2026 09-00-00")
    )
    after = await read_now(client, auth, connection)
    assert after["accounts"][0]["waiting"] == 0
    assert len(await transactions_of(client, auth, account)) == 5  # in by itself
    resp = await client.post(
        f"{URL}/{connection['id']}/unlink", json={"number": NUMBER}, headers=auth
    )
    assert resp.json()["accounts"][0]["linked_since"] is None
    fake_bml.pages[0].insert(
        0, entry("T6", "2026-12-15", -9, "Transfer Debit", "15-12-2026 10-00-00")
    )
    assert (await read_now(client, auth, connection))["accounts"][0][
        "waiting"
    ] == 1  # reviewed again


async def test_a_bank_row_settles_its_planned_transaction(client: AsyncClient, auth, fake_bml):
    account = await make_account(client, auth, account_number=NUMBER)

    async def plan(amount, day, vendor=None):
        body = {"type": "expense", "amount": amount, "category": "Bills", "planned": True,
                "account_id": account["id"], "transaction_date": day,
                "payment_method": "bank_transfer"}  # fmt: skip
        if vendor:
            body["vendor_name"] = vendor
        resp = await client.post("/api/v1/transactions", json=body, headers=auth)
        assert resp.status_code == 201, resp.text
        return resp.json()

    rent = await plan("500", "2026-12-03")  # T2: 500 out on 5 Dec, the same amount
    cafe = await plan("70", "2026-12-13", vendor="CAFE ONE")  # T4: 75 at CAFE ONE, a bill varies
    connection = await connect(client, auth)
    await link(client, auth, connection, account, since="2026-12-01")
    await read_now(client, auth, connection)
    made = {t["id"]: t for t in await transactions_of(client, auth, account)}
    assert len(made) == 4  # T1-T4, two of them the planned ones: nothing twice
    assert (made[rent["id"]]["transaction_date"], made[rent["id"]]["transaction_time"]) == (
        "2026-12-05",
        "15:10:25",
    )
    assert Decimal(made[cafe["id"]]["amount"]) == Decimal("75")  # the bank's amount
    assert not any(t["planned"] for t in made.values())
    kept = await entries(client)
    assert (kept["T2"].transaction_id, kept["T4"].transaction_id) == (
        uuid.UUID(rent["id"]),
        uuid.UUID(cafe["id"]),
    )


async def test_a_transfer_to_your_other_account_is_one_transfer(
    client: AsyncClient, auth, fake_bml
):
    fake_bml.second = [
        entry("S1", "2026-12-05", 500, "Transfer Credit", "05-12-2026 15-10-30", "ME")
    ]
    current = await make_account(client, auth, account_number=NUMBER)
    savings = await make_account(client, auth, name="Savings", account_number=NUMBER2)
    connection = await connect(client, auth)
    await read_now(client, auth, connection)
    await link(client, auth, connection, current, since="2026-12-01")  # savings is not linked
    transfers = [t for t in await transactions_of(client, auth, current) if t["type"] == "transfer"]
    assert [(t["account"]["id"], t["to_account"]["id"]) for t in transfers] == [
        (current["id"], savings["id"])
    ]
    review_savings = await review(client, auth, connection, savings)
    assert [r["duplicate"] for r in review_savings["rows"]] == ["transfer"]  # its other side


async def test_a_row_perhaps_entered_by_hand_waits_for_review(client: AsyncClient, auth, fake_bml):
    account = await make_account(client, auth, account_number=NUMBER)
    body = {"type": "expense", "amount": "75", "category": "Food", "account_id": account["id"],
            "transaction_date": "2026-12-14", "payment_method": "debit_card"}  # fmt: skip
    assert (await client.post("/api/v1/transactions", json=body, headers=auth)).status_code == 201
    connection = await connect(client, auth)
    await read_now(client, auth, connection)
    linked = (await link(client, auth, connection, account, since="2026-12-01"))["accounts"][0]
    assert linked["waiting"] == 1  # T4 may be the 75 typed in: you decide
    assert len(await transactions_of(client, auth, account)) == 4


async def test_linking_checks_the_currency_and_one_link_each(
    client: AsyncClient, auth, signup, fake_bml
):
    account = await make_account(client, auth, account_number=NUMBER)
    dollars = await make_account(
        client, auth, name="Dollars", currency="USD", exchange_rate="15.42"
    )
    other = await make_account(client, auth, name="Other")
    connection = await connect(client, auth)
    assert "same currency" in (await link(client, auth, connection, dollars, expect=422))["detail"]
    await link(client, auth, connection, account)
    taken = await link(client, auth, connection, other, expect=422)
    assert "Unlink it first" in taken["detail"]
    assert (
        "not a current"
        in (await link(client, auth, connection, other, number="4111XXXXXXXX2222", expect=422))[
            "detail"
        ]
    )
    bob = await signup("bob@example.com")
    assert (await link(client, bob, connection, account, expect=404))["detail"]


# --- the lock: a linked account's bank rows are the bank's ---------------------------------------

TX = "/api/v1/transactions"


async def linked_with_rows(client, auth, since="2026-12-06") -> tuple[dict, dict, dict]:
    """A linked account whose T3 (income 1000, 12 Dec) and T4 (expense 75, 14 Dec) came in by
    themselves; T1 and T2 are before the link and wait for review."""
    account = await make_account(client, auth, account_number=NUMBER)
    connection = await connect(client, auth)
    await read_now(client, auth, connection)
    await link(client, auth, connection, account, since=since)
    made = {t["description"]: t for t in await transactions_of(client, auth, account)}
    return account, connection, made


def hand(account, day, **extra) -> dict:
    return {"type": "expense", "amount": "12", "category": "Food", "account_id": account["id"],
            "transaction_date": day, "payment_method": "cash", **extra}  # fmt: skip


async def test_a_linked_accounts_bank_rows_keep_the_banks_facts(
    client: AsyncClient, auth, fake_bml
):
    _, _, made = await linked_with_rows(client, auth)
    cafe = made["CAFE ONE"]
    assert cafe["bank_held"] is True
    url = f"{TX}/{cafe['id']}"
    for change in ({"amount": "80"}, {"transaction_date": "2026-12-15"}, {"type": "income"}):
        resp = await client.patch(url, json=change, headers=auth)
        assert resp.status_code == 422, change
        assert "takes its transactions from BML" in resp.json()["detail"]
    yours = {"category": "Coffee", "vendor_name": "Cafe One", "description": "with Ali",
             "tags": ["work"]}  # fmt: skip
    assert (await client.patch(url, json=yours, headers=auth)).status_code == 200
    assert (
        await client.patch(url, json={"transaction_time": "08:30"}, headers=auth)
    ).status_code == 200  # a purchase has no time of the bank's
    deleted = await client.delete(url, headers=auth)
    assert (deleted.status_code, "leave it out" in deleted.json()["detail"]) == (422, True)


async def test_saving_a_bank_rows_time_to_the_minute_keeps_the_banks_seconds(
    client: AsyncClient, auth, fake_bml
):
    _, _, made = await linked_with_rows(client, auth, since="2026-12-01")
    sent = made["ALI AHMED"]  # T2, 15:10:25 by the bank
    url = f"{TX}/{sent['id']}"
    resp = await client.patch(url, json={"transaction_time": "15:10"}, headers=auth)
    assert resp.status_code == 200, resp.text  # what a form sends back, unchanged
    assert resp.json()["transaction_time"] == "15:10:25"
    assert (
        await client.patch(url, json={"transaction_time": "15:11"}, headers=auth)
    ).status_code == 422


async def test_a_time_added_to_a_bank_row_without_one_stays_yours(
    client: AsyncClient, auth, fake_bml
):
    _, _, made = await linked_with_rows(client, auth, since="2026-12-01")
    cafe = made["CAFE ONE"]  # a purchase: the bank gave its day but no time
    assert (cafe["bank_held"], cafe["bank_time"]) == (True, False)
    url = f"{TX}/{cafe['id']}"
    for when in ("08:30", "08:31", None):  # added, changed, cleared
        resp = await client.patch(url, json={"transaction_time": when}, headers=auth)
        assert resp.status_code == 200, (when, resp.text)
        assert resp.json()["transaction_time"] == (f"{when}:00" if when else None)
    sent = made["ALI AHMED"]  # a transfer: 15:10:25 is the bank's
    assert sent["bank_time"] is True
    cleared = await client.patch(
        f"{TX}/{sent['id']}", json={"transaction_time": None}, headers=auth
    )
    assert cleared.status_code == 422


async def test_a_linked_accounts_starting_balance_and_number_are_the_banks(
    client: AsyncClient, auth, fake_bml
):
    account, _, _ = await linked_with_rows(client, auth)
    url = f"/api/v1/accounts/{account['id']}"
    shown = (await client.get(url, headers=auth)).json()
    assert (shown["linked_bank"], shown["linked_since"]) == ("bml", "2026-12-06")
    for change in ({"opening_amount": "5"}, {"account_number": "7730000000009"}, {"bank": "MIB"}):
        resp = await client.patch(url, json=change, headers=auth)
        assert resp.status_code == 422, change
        assert "Unlink it" in resp.json()["detail"]
    same = {"name": "Main", "opening_amount": shown["opening_amount"], "account_number": NUMBER}
    assert (
        await client.patch(url, json=same, headers=auth)
    ).status_code == 200  # the rest is yours
    other = (await client.get("/api/v1/accounts", headers=auth)).json()
    assert all(a["linked_bank"] is None for a in other if a["id"] != account["id"])


async def test_by_hand_a_linked_account_takes_only_planned_ones(
    client: AsyncClient, auth, fake_bml
):
    account, _, _ = await linked_with_rows(client, auth)
    refused = await client.post(TX, json=hand(account, "2026-12-15"), headers=auth)
    assert refused.status_code == 422
    assert "add it as planned" in refused.json()["detail"]
    planned = await client.post(TX, json=hand(account, "2026-12-20", planned=True), headers=auth)
    assert planned.status_code == 201, planned.text
    posted = await client.post(f"{TX}/{planned.json()['id']}/post", json={}, headers=auth)
    assert posted.status_code == 422  # its row from the bank posts it
    before = await client.post(TX, json=hand(account, "2026-12-05"), headers=auth)
    assert before.status_code == 201  # before the link: yours
    assert before.json()["bank_held"] is False
    moved = await client.patch(
        f"{TX}/{before.json()['id']}", json={"transaction_date": "2026-12-15"}, headers=auth
    )
    assert moved.status_code == 422  # into the bank's days
    adjust = await client.post(
        f"/api/v1/accounts/{account['id']}/adjust", json={"amount": "5"}, headers=auth
    )
    assert adjust.status_code == 422
    assert "balance is the bank's" in adjust.json()["detail"]


async def test_bulk_trash_skips_the_banks_rows_and_undoing_the_import_may_take_them(
    client: AsyncClient, auth, fake_bml
):
    account, _, made = await linked_with_rows(client, auth)
    mine = (await client.post(TX, json=hand(account, "2026-12-05"), headers=auth)).json()
    resp = await client.post(
        f"{TX}/bulk/trash", json={"ids": [made["CAFE ONE"]["id"], mine["id"]]}, headers=auth
    )
    body = resp.json()
    assert body["updated"] == 1
    assert [s["id"] for s in body["skipped"]] == [made["CAFE ONE"]["id"]]
    batch = (await client.get("/api/v1/imports", headers=auth)).json()[0]
    undone = await client.delete(f"/api/v1/imports/{batch['id']}", headers=auth)
    assert undone.status_code == 200, undone.text
    assert await transactions_of(client, auth, account) == []


async def test_a_csv_cannot_add_to_a_linked_accounts_bank_days(client: AsyncClient, auth, fake_bml):
    account, _, _ = await linked_with_rows(client, auth)
    row = {"date": "2026-12-15", "time": None, "type": "expense", "amount": "9",
           "description": "x", "reference": "CSV1", "counterparty": "SHOP",
           "payment_method": "debit_card"}  # fmt: skip
    result = await commit(client, auth, account, [row])  # profile "bml": a statement file
    assert result["batch"]["imported_count"] == 0
    assert "add it as planned" in result["skipped"][0]["reason"]
    forged = await commit(client, auth, account, [row], profile="bml-live")  # not in the ledger
    assert forged["batch"]["imported_count"] == 0


async def test_leaving_out_a_bank_row_and_bringing_it_back(client: AsyncClient, auth, fake_bml):
    account, connection, made = await linked_with_rows(client, auth)
    cafe = made["CAFE ONE"]
    resp = await client.post(f"{URL}/transactions/{cafe['id']}/leave-out", headers=auth)
    assert resp.status_code == 204, resp.text
    assert (await entries(client))["T4"].status == "ignored"
    await read_now(client, auth, connection)
    assert len(await transactions_of(client, auth, account)) == 1  # not imported again
    back = await client.post(f"{TX}/{cafe['id']}/restore", headers=auth)
    assert back.status_code == 200, back.text  # it came from the bank: it may come back
    await read_now(client, auth, connection)
    assert (await entries(client))["T4"].status == "matched"
    mine = (await client.post(TX, json=hand(account, "2026-12-05"), headers=auth)).json()
    not_bank = await client.post(f"{URL}/transactions/{mine['id']}/leave-out", headers=auth)
    assert not_bank.status_code == 422
    missing = await client.post(f"{URL}/transactions/{uuid.uuid4()}/leave-out", headers=auth)
    assert missing.status_code == 404


async def test_a_bank_row_may_become_a_transfer_to_an_unlinked_account(
    client: AsyncClient, auth, fake_bml
):
    account, _, made = await linked_with_rows(client, auth)
    wallet = await make_account(client, auth, name="Wallet")
    cafe = made["CAFE ONE"]  # really cash taken to the wallet, say
    change = {"type": "transfer", "to_account_id": wallet["id"], "to_amount": "75"}
    resp = await client.patch(f"{TX}/{cafe['id']}", json=change, headers=auth)
    assert resp.status_code == 200, resp.text  # 75 still leaves the account on 14 Dec
    sent = (
        await client.post(TX, json=hand(wallet, "2026-12-12", amount="1000"), headers=auth)
    ).json()
    linked = await client.post(
        f"{TX}/link-transfer",
        json={"expense_id": sent["id"], "income_id": made["SARA ZAHIR"]["id"]},
        headers=auth,
    )
    assert linked.status_code == 200, linked.text  # the bank's 1000 still arrives on 12 Dec
    merged = linked.json()
    assert (merged["type"], merged["to_account"]["id"], merged["bank_held"]) == (
        "transfer",
        account["id"],
        True,
    )


async def test_a_salary_split_from_a_linked_account_plans_its_transfers(
    client: AsyncClient, auth, fake_bml
):
    _, _, made = await linked_with_rows(client, auth)
    pay = made["SARA ZAHIR"]  # 1000 in on 12 Dec, from the bank
    assert (
        await client.patch(f"{TX}/{pay['id']}", json={"category": "Salary"}, headers=auth)
    ).status_code == 200
    savings = await make_account(client, auth, name="Savings")
    lines = {"items": [{"target_type": "account", "target_id": savings["id"], "amount": "100"}]}
    resp = await client.post(f"{TX}/{pay['id']}/salary-split", json=lines, headers=auth)
    assert resp.status_code == 200, resp.text
    planned = await transactions_of(client, auth, savings, planned="true")
    assert [(t["type"], t["planned"]) for t in planned] == [
        ("transfer", True)
    ]  # the bank's row settles it


async def test_an_accounts_ledger_shows_the_banks_rows_beside_maalu(
    client: AsyncClient, auth, signup, fake_bml
):
    account, _, _ = await linked_with_rows(client, auth)  # T3, T4 in; T1, T2 wait
    summary = (await client.get(f"{URL}/accounts/{account['id']}/summary", headers=auth)).json()
    assert (summary["bank"], summary["number"], summary["linked"]) == ("bml", NUMBER, True)
    assert Decimal(summary["bank_balance"]) == Decimal("405")
    # linking started the empty account at the bank's opening balance (0 here): 1000 in, 75 out
    assert Decimal(summary["maalu_balance"]) == Decimal("925")
    assert (summary["waiting"], Decimal(summary["waiting_amount"])) == (2, Decimal("-520"))
    assert Decimal(summary["difference"]) == Decimal("-520")  # all of it the waiting rows
    assert (summary["left_out"], summary["not_settled"]) == (0, 0)
    resp = await client.get(
        f"{URL}/accounts/{account['id']}/rows", params={"limit": 3}, headers=auth
    )
    assert resp.headers["x-total-count"] == "4"
    assert [r["description"] for r in resp.json()] == ["CAFE ONE", "SARA ZAHIR", "ALI AHMED"]
    assert resp.json()[0]["status"] == "matched" and resp.json()[0]["transaction_id"]  # noqa: PT018
    waiting = await client.get(
        f"{URL}/accounts/{account['id']}/rows", params={"show": "waiting"}, headers=auth
    )
    assert {r["status"] for r in waiting.json()} == {"new"}
    plain = await make_account(client, auth, name="Wallet")
    assert (
        await client.get(f"{URL}/accounts/{plain['id']}/summary", headers=auth)
    ).status_code == 404
    bob = await signup("bob@example.com")
    assert (
        await client.get(f"{URL}/accounts/{account['id']}/rows", headers=bob)
    ).status_code == 404


async def test_rows_can_be_left_out_and_brought_back(client: AsyncClient, auth, fake_bml):
    account, _, made = await linked_with_rows(client, auth)
    rows = {r["description"]: r for r in (
        await client.get(f"{URL}/accounts/{account['id']}/rows", headers=auth)
    ).json()}  # fmt: skip
    service_charge = rows["Service Charge"]  # T1, waiting: before the link day
    assert (
        await client.post(f"{URL}/entries/{service_charge['id']}/leave-out", headers=auth)
    ).status_code == 204
    summary = (await client.get(f"{URL}/accounts/{account['id']}/summary", headers=auth)).json()
    assert (summary["waiting"], summary["left_out"]) == (1, 1)
    again = await client.post(f"{URL}/entries/{service_charge['id']}/leave-out", headers=auth)
    assert again.status_code == 422  # it no longer waits
    assert (
        await client.post(f"{URL}/entries/{service_charge['id']}/bring-back", headers=auth)
    ).status_code == 204
    assert (await entries(client))["T1"].status == "new"  # waiting again
    # an imported one left out from its transaction comes back with it
    cafe = made["CAFE ONE"]
    assert (
        await client.post(f"{URL}/transactions/{cafe['id']}/leave-out", headers=auth)
    ).status_code == 204
    assert (
        await client.post(f"{URL}/entries/{rows['CAFE ONE']['id']}/bring-back", headers=auth)
    ).status_code == 204
    assert (await entries(client))["T4"].status == "matched"
    assert any(t["id"] == cafe["id"] for t in await transactions_of(client, auth, account))


async def test_undoing_an_import_puts_its_rows_back_for_review(client: AsyncClient, auth, fake_bml):
    account = await make_account(client, auth, account_number=NUMBER)
    connection = await connect(client, auth)
    data = await fetch(client, auth, connection, account)
    made = await commit(client, auth, account, rows_from(data), profile="bml-live")
    resp = await client.delete(f"/api/v1/imports/{made['batch']['id']}", headers=auth)
    assert resp.status_code == 200, resp.text
    # waiting again at once, before any read
    assert len((await review(client, auth, connection, account))["rows"]) == 4


async def test_moving_read_from_earlier_reads_back_to_it(client: AsyncClient, auth, fake_bml):
    await make_account(client, auth, account_number=NUMBER)
    connection = await connect(client, auth, read_from="2026-12-05")
    await read_now(client, auth, connection)
    assert set(await entries(client)) == {"T2", "T3", "T4"}  # T1 (1 Dec) is before
    resp = await client.patch(
        f"{URL}/{connection['id']}", json={"read_from": "2026-11-01"}, headers=auth
    )
    assert resp.json()["read_from"] == "2026-11-01"
    await read_now(client, auth, connection)
    assert set(await entries(client)) == {"T1", "T2", "T3", "T4"}


async def test_a_new_connection_reads_everything_the_bank_keeps(
    client: AsyncClient, auth, fake_bml
):
    await make_account(client, auth, account_number=NUMBER)
    connection = await connect(client, auth, read_from=None)
    assert connection["read_from"] is None
    await read_now(client, auth, connection)
    assert set(await entries(client)) == {"T1", "T2", "T3", "T4"}
    snapshot = (await stored(client)).accounts[0]
    assert snapshot["read_to_end"] is True  # read to BML's last page


async def test_everything_can_be_chosen_as_the_start(client: AsyncClient, auth, fake_bml):
    await make_account(client, auth, account_number=NUMBER)
    connection = await connect(client, auth, read_from="2026-12-05")
    await read_now(client, auth, connection)
    resp = await client.patch(f"{URL}/{connection['id']}", json={"read_from": None}, headers=auth)
    assert resp.json()["read_from"] is None
    await read_now(client, auth, connection)
    assert set(await entries(client)) == {"T1", "T2", "T3", "T4"}


async def test_an_emptied_ledger_is_read_again_in_full(client: AsyncClient, auth, fake_bml):
    await make_account(client, auth, account_number=NUMBER)
    connection = await connect(client, auth, read_from=None)
    await read_now(client, auth, connection)
    async with client.session_factory() as db:  # as a reset would, keeping the connection
        await db.execute(delete(BankEntry))
        await db.commit()
    await read_now(client, auth, connection)
    assert len(await entries(client)) == 4


async def test_rows_read_before_the_number_was_set_join_the_account_later(
    client: AsyncClient, auth, fake_bml
):
    account = await make_account(client, auth)
    connection = await connect(client, auth)
    await read_now(client, auth, connection)
    assert all(e.account_id is None for e in (await entries(client)).values())
    resp = await client.patch(
        f"/api/v1/accounts/{account['id']}", json={"account_number": NUMBER}, headers=auth
    )
    assert resp.status_code == 200, resp.text
    data = await review(client, auth, connection, account)  # no read in between
    assert len(data["rows"]) == 4
    await commit(client, auth, account, rows_from(data), profile="bml-live")
    kept = await entries(client)
    assert {str(e.account_id) for e in kept.values()} == {account["id"]}  # set by the import


async def test_holds_are_kept_beside_the_rows_and_released_when_gone(
    client: AsyncClient, auth, fake_bml
):
    account = await make_account(client, auth, account_number=NUMBER)
    connection = await connect(client, auth)
    fake_bml.holds = [
        {"LockedID": "L1", "FromDate": "2026-12-15", "LockedAmount": 50, "Description": "CAFE ONE"}
    ]
    after = await read_now(client, auth, connection)
    assert Decimal(after["accounts"][0]["held"]) == Decimal("50")
    assert len((await review(client, auth, connection, account))["rows"]) == 4  # holds wait apart
    fake_bml.holds = []
    after = await read_now(client, auth, connection)
    assert Decimal(after["accounts"][0]["held"]) == 0
    assert (await entries(client))["L1"].state == "released"


async def test_a_hold_bml_still_lists_is_not_released_for_a_field_it_cannot_read(
    client: AsyncClient, auth, fake_bml
):
    await make_account(client, auth, account_number=NUMBER)
    connection = await connect(client, auth)
    hold = {"LockedID": "L1", "FromDate": "2026-12-15", "LockedAmount": 50, "Description": "CAFE"}
    fake_bml.holds = [hold]
    await read_now(client, auth, connection)
    fake_bml.holds = [{**hold, "FromDate": "soon"}]  # listed still, but its day can't be read
    after = await read_now(client, auth, connection)
    assert (await entries(client))["L1"].state == "pending"
    assert Decimal(after["accounts"][0]["held"]) == Decimal("50")


async def test_a_page_with_nothing_to_keep_does_not_end_the_read(
    client: AsyncClient, auth, fake_bml
):
    await make_account(client, auth, account_number=NUMBER)
    fake_bml.pages = [[entry("Z1", "2026-12-15", 0)], *fake_bml.pages]  # nothing moved on page 1
    connection = await connect(client, auth)
    await read_now(client, auth, connection)
    assert set(await entries(client)) == {"T1", "T2", "T3", "T4"}


async def test_a_purchase_made_before_read_from_does_not_end_the_read(
    client: AsyncClient, auth, fake_bml
):
    # BML pages by the booking day: P1 was booked on the 12th but made on the 9th, and the next
    # page still holds a row booked on the 10th
    await make_account(client, auth, account_number=NUMBER)
    fake_bml.pages = [
        [entry("P1", "2026-12-12", -40, "Purchase", "09-12-2026 678443", "CAFE ONE")],
        [entry("T5", "2026-12-10", -60)],
    ]
    connection = await connect(client, auth, read_from="2026-12-10")
    await read_now(client, auth, connection)
    assert set(await entries(client)) == {"T5"}  # P1 happened before read_from


async def test_a_read_the_bank_breaks_off_keeps_none_of_it(client: AsyncClient, auth, fake_bml):
    # the worker's read: the history came, then the holds failed
    await make_account(client, auth, account_number=NUMBER)
    connection = await connect(client, auth)
    fake_bml.holds_down = True
    assert await jobs.read_bank_ledgers(client.session_factory) == 0
    assert await entries(client) == {}
    after = await listed(client, auth)
    assert (after["last_fetched_at"], after["status"]) == (None, "ok")
    assert "Try later" in after["last_error"]
    fake_bml.holds_down = False
    after = await read_now(client, auth, connection)
    assert (len(await entries(client)), after["last_error"]) == (4, None)


async def test_each_read_says_when_it_ended_though_it_failed_as_before(
    client: AsyncClient, auth, fake_bml
):
    # Read now waits for this to change: the same failure twice changes nothing else
    await make_account(client, auth, account_number=NUMBER)
    connection = await connect(client, auth)
    fake_bml.holds_down = True
    first = await read_now(client, auth, connection)
    second = await read_now(client, auth, connection)
    assert first["last_error"] == second["last_error"]
    assert first["read_ended_at"] is not None
    assert second["read_ended_at"] != first["read_ended_at"]


async def test_a_change_to_a_field_maalu_does_not_read_is_kept(client: AsyncClient, auth, fake_bml):
    # the drawer shows the row as the bank sent it, so that is kept up to date too
    await make_account(client, auth, account_number=NUMBER)
    connection = await connect(client, auth)
    await read_now(client, auth, connection)
    fake_bml.pages[0][0] = {**fake_bml.pages[0][0], "valueDate": "2026-12-15"}
    await read_now(client, auth, connection)
    t4 = (await entries(client))["T4"]
    assert t4.raw["valueDate"] == "2026-12-15"
    assert t4.changed_at is not None


async def test_two_sign_ins_to_one_account_show_the_latest_read(
    client: AsyncClient, auth, fake_bml
):
    account = await make_account(client, auth, account_number=NUMBER)
    await connect(client, auth)
    second = await connect(client, auth, token="good-2")  # the first one's token, replaced since
    await read_now(client, auth, second)
    summary = await client.get(f"{URL}/accounts/{account['id']}/summary", headers=auth)
    assert summary.json()["read_at"] is not None  # not the first sign-in, never read


async def test_new_rows_and_a_refused_sign_in_are_notified(client: AsyncClient, auth, fake_bml):
    await make_account(client, auth, account_number=NUMBER, name="BML Current")
    connection = await connect(client, auth)
    await read_now(client, auth, connection)
    notes = (await client.get("/api/v1/notifications", headers=auth)).json()
    assert [(n["kind"], n["title"]) for n in notes if n["kind"].startswith("bank")] == [
        ("bank_rows_waiting", "4 new rows from the bank for BML Current")
    ]
    await age_refresh(client, hours=0, refresh_token="revoked", expired=True)
    await read_now(client, auth, connection)
    notes = (await client.get("/api/v1/notifications", headers=auth)).json()
    assert "bank_reconnect" in {n["kind"] for n in notes}


def minute_passes(fake_bml, monkeypatch) -> list[float]:
    """Replace the wait: note it, and give BML's calls back as a minute would."""
    waits: list[float] = []

    async def wait(seconds: float) -> None:
        waits.append(seconds)
        fake_bml.calls_left = 60

    monkeypatch.setattr(bml, "_sleep", wait)
    return waits


async def test_used_up_calls_wait_a_minute_before_the_next(
    client: AsyncClient, auth, fake_bml, monkeypatch
):
    waits = minute_passes(fake_bml, monkeypatch)
    account = await make_account(client, auth, account_number=NUMBER)
    connection = await connect(client, auth)
    fake_bml.calls_left = 2  # the dashboard and page 1, then none left
    data = await fetch(client, auth, connection, account)
    assert len(data["rows"]) == 4
    assert waits == [60]  # waited before page 2, so BML never had to say no


async def test_bmls_500_for_a_used_up_limit_is_waited_out(
    client: AsyncClient, auth, fake_bml, monkeypatch
):
    waits = minute_passes(fake_bml, monkeypatch)
    account = await make_account(client, auth, account_number=NUMBER)
    connection = await connect(client, auth)
    fake_bml.calls_left = 0  # used up by something else: the first call gets BML's 500
    data = await fetch(client, auth, connection, account)
    assert len(data["rows"]) == 4
    assert waits == [60]


async def test_a_500_with_calls_left_is_an_error_at_once(
    client: AsyncClient, auth, fake_bml, monkeypatch
):
    waits = minute_passes(fake_bml, monkeypatch)
    await make_account(client, auth, account_number=NUMBER)
    connection = await connect(client, auth)
    fake_bml.calls_left = 30
    original = fake_bml.api
    fake_bml.api = lambda path: (  # type: ignore[method-assign]
        httpx.Response(500, json={"success": False}) if "/history/" in path else original(path)
    )
    after = await read_now(client, auth, connection)
    assert "error (500)" in after["last_error"]  # shown on the connection
    assert waits == []


async def test_since_leaves_out_older_rows(client: AsyncClient, auth, fake_bml):
    account = await make_account(client, auth, account_number=NUMBER)
    connection = await connect(client, auth)
    data = await fetch(client, auth, connection, account, since="2026-12-05")
    assert [bml_id(r["reference"]) for r in data["rows"]] == ["T2", "T3", "T4"]


async def test_an_account_the_sign_in_does_not_reach_is_refused(
    client: AsyncClient, auth, fake_bml
):
    account = await make_account(client, auth, account_number="7730000000999")
    connection = await connect(client, auth)
    resp = await fetch(client, auth, connection, account, expect=422)
    assert "account number the bank shows" in resp["detail"]


async def start_sign_in(client, auth, fake_bml) -> tuple[dict, dict]:
    resp = await client.post(f"{URL}/bml/sign-in", headers=auth)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    query = parse_qs(urlparse(body["url"]).query)
    fake_bml.challenge = query["code_challenge"][0]  # what BML keeps from its sign-in page
    return body, query


async def test_connecting_through_bmls_own_sign_in(client: AsyncClient, auth, fake_bml):
    body, query = await start_sign_in(client, auth, fake_bml)
    assert body["url"].startswith(f"{bml.BASE_URL}/oauth/authorize?")
    assert (query["client_id"], query["code_challenge_method"]) == ([bml.CLIENT_ID], ["S256"])
    # BML sends the browser on to its app's address; that address is pasted back
    address = f"{bml.REDIRECT_URI}?code=code-1&state={query['state'][0]}"
    finish = {"link": body["link"], "address": address, "read_from": READ_FROM}
    made = await client.post(f"{URL}/bml/sign-in/finish", json=finish, headers=auth)
    assert made.status_code == 201, made.text
    assert made.json()["accounts"][0]["number"] == NUMBER
    again = await client.post(f"{URL}/bml/sign-in/finish", json=finish, headers=auth)
    assert again.status_code == 422  # BML's code works once
    assert "Start again" in again.json()["detail"]


async def test_a_sign_in_is_finished_only_by_its_own_start(
    client: AsyncClient, auth, signup, fake_bml
):
    body, query = await start_sign_in(client, auth, fake_bml)
    other = f"{bml.REDIRECT_URI}?code=code-1&state=someone-else"
    resp = await client.post(
        f"{URL}/bml/sign-in/finish", json={"link": body["link"], "address": other}, headers=auth
    )
    assert "another sign-in" in resp.json()["detail"]
    address = f"{bml.REDIRECT_URI}?code=code-1&state={query['state'][0]}"
    bob = await signup("bob@example.com")
    for link, who in ((body["link"], bob), ("not-a-sign-in", auth)):
        resp = await client.post(
            f"{URL}/bml/sign-in/finish", json={"link": link, "address": address}, headers=who
        )
        assert (resp.status_code, "run out" in resp.json()["detail"]) == (422, True)
    no_code = await client.post(
        f"{URL}/bml/sign-in/finish",
        json={"link": body["link"], "address": bml.REDIRECT_URI},
        headers=auth,
    )
    assert "no code" in no_code.json()["detail"]


async def test_a_sign_in_keeps_the_tokens_bml_gave_for_its_code(
    client: AsyncClient, auth, fake_bml
):
    # the code works once: refreshing straight after would spend the token for nothing, and if
    # that failed the sign-in would be lost
    body, query = await start_sign_in(client, auth, fake_bml)
    fake_bml.refresh_tokens.clear()  # a refresh now would be refused
    address = f"{bml.REDIRECT_URI}?code=code-1&state={query['state'][0]}"
    finish = {"link": body["link"], "address": address, "read_from": READ_FROM}
    made = await client.post(f"{URL}/bml/sign-in/finish", json=finish, headers=auth)
    assert made.status_code == 201, made.text
    kept = json.loads(decrypt_secret((await stored(client)).credentials))
    assert kept["refresh_token"] == "good-1"  # the code's own, not refreshed


async def test_a_sign_in_bml_cannot_answer_is_not_called_refused(
    client: AsyncClient, auth, fake_bml
):
    body, query = await start_sign_in(client, auth, fake_bml)
    fake_bml.token_service_down = True
    address = f"{bml.REDIRECT_URI}?code=code-1&state={query['state'][0]}"
    resp = await client.post(
        f"{URL}/bml/sign-in/finish", json={"link": body["link"], "address": address}, headers=auth
    )
    assert resp.status_code == 502, resp.text
    garbled = await client.post(
        f"{URL}/bml/sign-in/finish",
        json={"link": body["link"], "address": "https://[app.bml?code=1"},
        headers=auth,
    )
    assert (garbled.status_code, "copy the whole address" in garbled.json()["detail"]) == (
        422,
        True,
    )


async def test_a_refused_refresh_asks_to_reconnect(client: AsyncClient, auth, fake_bml):
    await make_account(client, auth, account_number=NUMBER)
    connection = await connect(client, auth)
    await age_refresh(client, hours=0, refresh_token="revoked", expired=True)
    after = await read_now(client, auth, connection)
    assert after["status"] == "reconnect"
    assert "refresh token" in after["last_error"]


async def test_the_connections_list_pages_like_the_others(client: AsyncClient, auth, fake_bml):
    first = await connect(client, auth)
    second = await connect(client, auth, token="good-2")  # the first one's token, replaced since
    resp = await client.get(URL, params={"limit": 1, "offset": 1}, headers=auth)
    assert [c["id"] for c in resp.json()] == [second["id"]]
    assert resp.headers["x-total-count"] == "2"
    every = await client.get(URL, headers=auth)  # no limit: all of them
    assert [c["id"] for c in every.json()] == [first["id"], second["id"]]


async def test_the_accounts_can_be_listed_again_when_connecting_could_not(
    client: AsyncClient, auth, signup, fake_bml
):
    # connected, but BML could not list the accounts then: nothing to fetch into without them
    fake_bml.dashboard_down = True
    made = await connect(client, auth)
    assert (made["accounts"], bool(made["last_error"])) == ([], True)
    fake_bml.dashboard_down = False
    bob = await signup("bob@example.com")
    assert (await client.post(f"{URL}/{made['id']}/accounts", headers=bob)).status_code == 404
    # a refusal asks for a new sign-in, and a later answer shows the sign-in works after all
    fake_bml.dashboard_refuses = True
    assert (await client.post(f"{URL}/{made['id']}/accounts", headers=auth)).status_code == 422
    assert (await client.get(URL, headers=auth)).json()[0]["status"] == "reconnect"
    fake_bml.dashboard_refuses = False
    resp = await client.post(f"{URL}/{made['id']}/accounts", headers=auth)
    assert resp.status_code == 200, resp.text
    listed = resp.json()
    assert ([a["number"] for a in listed["accounts"]], listed["status"], listed["last_error"]) == (
        [NUMBER, "4111XXXXXXXX2222"],
        "ok",
        None,
    )


async def test_connections_are_private_and_can_be_removed(
    client: AsyncClient, auth, signup, fake_bml
):
    connection = await connect(client, auth)
    other = await signup("bob@example.com")
    assert (await client.delete(f"{URL}/{connection['id']}", headers=other)).status_code == 404
    assert (await client.post(f"{URL}/{connection['id']}/read", headers=other)).status_code == 404
    assert (await client.delete(f"{URL}/{connection['id']}", headers=auth)).status_code == 204
    assert (await client.get(URL, headers=auth)).json() == []


# --- reading a history entry -------------------------------------------------------------------


def test_a_transfer_takes_its_time_from_the_narrative():
    row = bml.to_row(entry("T9", "2026-05-16", -500, n1="16-05-2026 15-10-25", reference="FT9"))
    assert (row.date, row.time, row.type) == (
        date(2026, 5, 16),
        time(15, 10, 25),
        TransactionType.EXPENSE,
    )
    assert (row.amount, row.reference, row.counterparty) == (
        Decimal("500"),
        "T9|-500|",
        "ALI AHMED",
    )
    assert row.description == "ALI AHMED"  # BML's reference and the channel stay in the raw row


def test_a_purchase_takes_its_day_but_no_time():
    # the six digits after the date are a card code, not a time; the day is before the booking
    item = {
        **entry("T9", "2026-05-15", -75, "Purchase", "13-05-2026 678443", "SHOP"),
        "narrative3": "HULHUMALE MV MV 260513",
    }
    row = bml.to_row(item)
    assert (row.date, row.time, row.counterparty) == (date(2026, 5, 13), None, "SHOP")
    assert row.payment_method.value == "debit_card"
    assert row.description == "SHOP, HULHUMALE"


def test_a_purchase_abroad_names_the_country_when_the_town_is_a_phone_or_website():
    def note(place):
        item = {
            **entry("T9", "2026-05-15", -9, "Purchase", "13-05-2026 1", "APPLE.COM"),
            "narrative3": place,
        }
        return bml.to_row(item).description

    assert note("800-676-2775 US US 260511") == "APPLE.COM, US"
    assert note("Amzn.combillUS US 261111") == "APPLE.COM, US"  # the town runs into the country
    assert note("BANGKOK TH TH 261014") == "APPLE.COM, BANGKOK"
    assert note("something else") == "APPLE.COM"


def test_a_favara_row_names_the_sender_from_the_first_narrative():
    item = {
        **entry("T9", "2026-12-06", 150, "Favara Credit", "MIB - ALI.AHMED", "90100000000001000"),
        "narrative3": "06-12-2026 14-02-11",
        "balance": "612.40",
    }
    row = bml.to_row(item)
    assert (row.counterparty, row.date, row.time) == (
        "MIB - ALI.AHMED",
        date(2026, 12, 6),
        time(14, 2, 11),
    )
    assert row.description == "ALI.AHMED (MIB)"
    assert row.balance == Decimal("612.40")


def test_an_older_favara_row_names_the_sender_and_takes_the_time_from_its_payment_id():
    # seen on a real account: older rows put the payment id first and the name second, with no
    # time of their own; the id starts with the moment it was sent, two days before BML booked it
    row = bml.to_row(
        entry(
            "T9",
            "2026-05-17",
            150,
            "Favara Credit",
            "MADVIPS20260515000806682144f3bb5",
            "MIB - ALI.AHMED",
        )
        | {"narrative3": "Internet Banking"}
    )
    assert (row.counterparty, row.description) == ("MIB - ALI.AHMED", "ALI.AHMED (MIB)")
    assert (row.date, row.time) == (date(2026, 5, 15), time(0, 8, 6))
    named_later = bml.to_row(
        entry(
            "T8",
            "2026-05-17",
            1,
            "Favara Debit",
            "MIB - ALI",
            "90100000000001000",
            reference="MALBIPS20260516101850X",
        )
    )
    assert (named_later.date, named_later.time) == (date(2026, 5, 16), time(10, 18, 50))


def test_a_favara_row_without_a_name_gives_the_account_number():
    row = bml.to_row(
        entry("T9", "2026-05-17", 5, "Favara Credit", "Favara Credit", "90100000000001000")
    )
    assert (row.counterparty, row.description) == (
        "90100000000001000",
        "Favara from 90100000000001000",
    )


def test_an_atm_row_takes_its_year_first_time_and_names_the_atm():
    item = {
        **entry("T9", "2026-11-12", -50, "ATM Withdrawal", "2026-11-11 15-43-27", "ATM134 375034"),
        "narrative3": "SH.MAAUNGOODHOO ATM MAAUNGOODH",
    }
    row = bml.to_row(item)
    assert (row.date, row.time) == (date(2026, 11, 11), time(15, 43, 27))
    assert (row.counterparty, row.description) == ("", "ATM Withdrawal, SH.MAAUNGOODHOO")
    deposit = bml.to_row({**item, "description": "Cash Deposit-ATM", "amount": 100})
    assert deposit.description == "Cash Deposit, SH.MAAUNGOODHOO"


def test_a_transfer_without_a_name_in_narrative2_looks_in_the_others():
    odd = bml.to_row(
        entry("T9", "2026-05-14", 500, "Transfer Credit", "SCHOOL", "")
        | {"narrative3": "BLAZ1I6OJK"}
    )
    assert odd.description == "SCHOOL"
    nameless = bml.to_row(
        entry("T8", "2026-05-14", 1, "Transfer Credit", "14-05-2026 13-31-47", "")
    )
    assert (nameless.counterparty, nameless.description) == ("", "Transfer Credit")


def test_other_rows_fall_back_to_the_booking_date_and_a_reference():
    row = bml.to_row(entry("", "2026-05-14T00:00:00", 12.5, "Interest", "", "", reference="R1"))
    assert (row.date, row.time, row.type, row.reference) == (
        date(2026, 5, 14), None, TransactionType.INCOME, "R1|12.5|"
    )  # fmt: skip
    plain = bml.to_row(entry("", "2026-05-14", -3, "Charge", "", ""))
    assert plain.reference.startswith("bml:")
    assert plain.reference == bml.to_row(entry("", "2026-05-14", -3, "Charge", "", "")).reference


def test_a_reversal_sharing_its_id_is_a_row_of_its_own():
    # seen on a real account: an ATM withdrawal and its refund, one after the other, one BML id
    out = {**entry("FT1\\BNK", "2026-04-22", -50, "ATM Withdrawal"), "balance": 444.5}
    back = {**entry("FT1\\BNK", "2026-04-22", 50, "ATM Withdrawal"), "balance": 494.5}
    keys = {bml.to_row(out).reference, bml.to_row(back).reference}
    assert keys == {"FT1\\BNK|-50|444.5", "FT1\\BNK|50|494.5"}


async def test_both_rows_of_a_reversal_reach_the_ledger(client: AsyncClient, auth, fake_bml):
    await make_account(client, auth, account_number=NUMBER)
    connection = await connect(client, auth)
    fake_bml.pages[0] += [
        {**entry("ATM1", "2026-12-10", -50, "ATM Withdrawal"), "balance": 444.5},
        {**entry("ATM1", "2026-12-10", 50, "ATM Withdrawal"), "balance": 494.5},
    ]
    await read_now(client, auth, connection)
    async with client.session_factory() as db:
        atm = [
            e
            for e in (await db.scalars(select(BankEntry))).all()
            if e.external_id.startswith("ATM1|")
        ]
    assert sorted(str(e.amount) for e in atm) == ["50.0000", "50.0000"]
    assert {e.type for e in atm} == {TransactionType.EXPENSE, TransactionType.INCOME}


def test_a_row_where_nothing_moved_is_skipped():
    assert bml.to_row(entry("T9", "2026-05-14", 0)) is None


async def test_a_read_parses_the_kept_rows_again(client: AsyncClient, auth, fake_bml):
    # rows kept by an older parser follow a newer one on the next read, though BML sends them no
    # more: the raw row is the truth, and a better reading of it is no change at the bank
    await make_account(client, auth, account_number=NUMBER)
    connection = await connect(client, auth)
    await read_now(client, auth, connection)
    t2 = select(BankEntry).where(BankEntry.external_id.startswith("T2|"))
    async with client.session_factory() as db:
        kept = (await db.scalars(t2)).one()
        kept.description, kept.happened_at = "Transfer Debit · ALI AHMED · FT1", None
        await db.commit()
    await read_now(client, auth, connection)
    async with client.session_factory() as db:
        kept = (await db.scalars(t2)).one()
    assert (kept.description, kept.happened_at, kept.changed_at) == (
        "ALI AHMED",
        time(15, 10, 25),
        None,
    )


# --- the review and automatic import keep to what the bank says ------------------------------


async def test_an_account_can_be_unlinked_after_its_connection_is_gone(
    client: AsyncClient, auth, signup, fake_bml
):
    account, connection, _ = await linked_with_rows(client, auth)
    assert (await client.delete(f"{URL}/{connection['id']}", headers=auth)).status_code == 204
    held = await client.post(TX, json=hand(account, "2026-12-15"), headers=auth)
    assert held.status_code == 422  # still the bank's days, though no sign-in reads them
    bob = await signup("bob@example.com")
    unlink = f"{URL}/accounts/{account['id']}/unlink"
    assert (await client.post(unlink, headers=bob)).status_code == 404
    assert (await client.post(unlink, headers=auth)).status_code == 204
    mine = await client.post(TX, json=hand(account, "2026-12-15"), headers=auth)
    assert mine.status_code == 201, mine.text  # the account is yours again


async def test_a_review_refuses_an_account_in_another_currency(client: AsyncClient, auth, fake_bml):
    fake_bml.second = [entry("U1", "2026-12-10", -2.75, "Purchase", "08-12-2026 1", "SHOP")]
    fake_bml.second_currency = "USD"
    rufiyaa = await make_account(client, auth, name="Rufiyaa", account_number=NUMBER2)
    connection = await connect(client, auth)
    await read_now(client, auth, connection)
    refused = await review(client, auth, connection, rufiyaa, expect=422)
    assert "USD" in refused["detail"]  # not 2.75 rufiyaa


async def test_a_review_holds_at_most_what_one_import_takes(
    client: AsyncClient, auth, fake_bml, monkeypatch
):
    monkeypatch.setattr("app.services.bank_ledger.MAX_STATEMENT_ROWS", 3)
    account = await make_account(client, auth, account_number=NUMBER)
    connection = await connect(client, auth)
    data = await fetch(client, auth, connection, account)
    assert [bml_id(r["reference"]) for r in data["rows"]] == ["T1", "T2", "T3"]  # the oldest
    assert data["closing_balance"] is None  # the bank's is after T4, which waits


async def test_relinking_leaves_imported_rows_with_their_transactions(
    client: AsyncClient, auth, fake_bml
):
    first, connection, _ = await linked_with_rows(client, auth)  # T3, T4 in; T1, T2 wait
    unlinked = await client.post(
        f"{URL}/{connection['id']}/unlink", json={"number": NUMBER}, headers=auth
    )
    assert unlinked.status_code == 200, unlinked.text
    second = await make_account(client, auth, name="Second")
    await link(client, auth, connection, second, since="2026-12-20")
    kept = await entries(client)
    assert {k: str(kept[k].account_id) for k in ("T1", "T4")} == {
        "T1": second["id"],  # waiting: the new account's
        "T4": first["id"],  # still the transaction it is in
    }


async def test_two_planned_payments_alike_leave_the_row_for_review(
    client: AsyncClient, auth, fake_bml
):
    account = await make_account(client, auth, account_number=NUMBER)
    for vendor in ("Landlord", "Insurer"):  # both 500 on the 3rd; T2 is 500 out on the 5th
        body = {"type": "expense", "amount": "500", "category": "Bills", "planned": True,
                "account_id": account["id"], "transaction_date": "2026-12-03",
                "vendor_name": vendor, "payment_method": "bank_transfer"}  # fmt: skip
        assert (await client.post(TX, json=body, headers=auth)).status_code == 201
    connection = await connect(client, auth)
    await read_now(client, auth, connection)
    await link(client, auth, connection, account, since="2026-12-01")
    assert (await entries(client))["T2"].status == "new"  # which one it is, you decide
    assert len(await transactions_of(client, auth, account, planned="true")) == 2


async def test_a_purchase_and_a_payment_alike_are_not_a_transfer(
    client: AsyncClient, auth, fake_bml
):
    fake_bml.pages = [[entry("P1", "2026-12-05", -500, "Purchase", "05-12-2026 678443", "SHOP")]]
    fake_bml.second = [entry("S1", "2026-12-05", 500, "Transfer Credit", "", "A FRIEND")]
    current = await make_account(client, auth, account_number=NUMBER)
    await make_account(client, auth, name="Savings", account_number=NUMBER2)
    connection = await connect(client, auth)
    await read_now(client, auth, connection)
    await link(client, auth, connection, current, since="2026-12-01")
    [made] = await transactions_of(client, auth, current)
    assert made["type"] == "expense"


async def test_a_transfer_never_goes_into_an_archived_account(client: AsyncClient, auth, fake_bml):
    fake_bml.second = [entry("S1", "2026-12-05", 500, "Transfer Credit", "", "ME")]
    current = await make_account(client, auth, account_number=NUMBER)
    savings = await make_account(client, auth, name="Savings", account_number=NUMBER2)
    connection = await connect(client, auth)
    await read_now(client, auth, connection)
    archived = await client.post(f"/api/v1/accounts/{savings['id']}/archive", headers=auth)
    assert archived.status_code == 200, archived.text
    await link(client, auth, connection, current, since="2026-12-01")
    made = await transactions_of(client, auth, current)
    assert len(made) == 4  # T2 too, as an expense
    assert all(t["type"] != "transfer" for t in made)


async def test_restoring_a_left_out_row_ties_it_to_its_transaction_at_once(
    client: AsyncClient, auth, fake_bml
):
    account, _, made = await linked_with_rows(client, auth)
    cafe = made["CAFE ONE"]
    assert (
        await client.post(f"{URL}/transactions/{cafe['id']}/leave-out", headers=auth)
    ).status_code == 204
    assert (await client.post(f"{TX}/{cafe['id']}/restore", headers=auth)).status_code == 200
    t4 = (await entries(client))["T4"]  # matched again now, not at the next read
    assert (t4.status, str(t4.transaction_id)) == ("matched", cafe["id"])
    resp = await client.post(f"{URL}/entries/{t4.id}/bring-back", headers=auth)
    assert resp.status_code == 422  # nothing left out to bring back, so no second CAFE ONE
    assert len(await transactions_of(client, auth, account)) == 2


async def test_a_hand_entered_transaction_on_the_banks_days_can_be_left_out(
    client: AsyncClient, auth, fake_bml
):
    account = await make_account(client, auth, account_number=NUMBER)
    mine = (await client.post(TX, json=hand(account, "2026-12-15"), headers=auth)).json()
    connection = await connect(client, auth)
    await read_now(client, auth, connection)
    await link(client, auth, connection, account, since="2026-12-06")  # the 15th is the bank's
    assert (await client.delete(f"{TX}/{mine['id']}", headers=auth)).status_code == 422
    resp = await client.post(f"{URL}/transactions/{mine['id']}/leave-out", headers=auth)
    assert resp.status_code == 204, resp.text
    assert all(t["id"] != mine["id"] for t in await transactions_of(client, auth, account))


async def test_a_bank_row_sent_back_with_another_amount_is_not_the_banks(
    client: AsyncClient, auth, fake_bml
):
    account = await make_account(client, auth, account_number=NUMBER)
    body = {"type": "expense", "amount": "75", "category": "Food", "account_id": account["id"],
            "transaction_date": "2026-12-14", "payment_method": "debit_card"}  # fmt: skip
    assert (await client.post(TX, json=body, headers=auth)).status_code == 201
    connection = await connect(client, auth)
    await read_now(client, auth, connection)
    await link(client, auth, connection, account, since="2026-12-01")  # T4 waits: maybe the 75
    [t4] = rows_from(await review(client, auth, connection, account))
    forged = await commit(client, auth, account, [{**t4, "amount": "999"}], profile="bml-live")
    assert forged["batch"]["imported_count"] == 0
    assert (await entries(client))["T4"].status == "new"
    kept = await commit(client, auth, account, [t4], profile="bml-live")
    assert kept["batch"]["imported_count"] == 1


async def test_an_import_settles_only_its_own_accounts_rows(client: AsyncClient, auth, fake_bml):
    fake_bml.second = [entry("S1", "2026-12-05", 500, "Transfer Credit", "", "ME")]
    current = await make_account(client, auth, account_number=NUMBER)
    savings = await make_account(client, auth, name="Savings", account_number=NUMBER2)
    connection = await connect(client, auth)
    await read_now(client, auth, connection)
    s1 = (await entries(client))["S1"]
    row = {"date": "2026-12-05", "time": None, "type": "income", "amount": "500",
           "description": "", "reference": s1.external_id, "counterparty": "ME",
           "payment_method": "bank_transfer", "skip": True}  # fmt: skip
    await commit(client, auth, current, [row], profile="bml-live")  # another account's row
    s1 = (await entries(client))["S1"]
    assert (s1.status, str(s1.account_id)) == ("new", savings["id"])


async def test_a_statement_cannot_set_where_a_linked_account_starts(
    client: AsyncClient, auth, fake_bml
):
    account = await make_account(client, auth, account_number=NUMBER, opening_amount="0")
    connection = await connect(client, auth)
    await read_now(client, auth, connection)
    await link(client, auth, connection, account, since="2026-12-20")  # nothing in it yet
    row = {"date": "2026-12-01", "time": None, "type": "expense", "amount": "9",
           "description": "x", "reference": "CSV1", "counterparty": "SHOP",
           "payment_method": "debit_card"}  # fmt: skip
    refused = await commit(client, auth, account, [row], expect=422, opening_amount="5000")
    assert "linked to its bank" in refused["detail"]


async def test_merging_two_bank_rows_into_a_transfer_keeps_the_income_from_coming_back(
    client: AsyncClient, auth, fake_bml
):
    # three days apart: too far for the import to pair them, near enough to merge by hand
    fake_bml.second = [entry("S1", "2026-12-08", 500, "Transfer Credit", "", "ME")]
    current = await make_account(client, auth, account_number=NUMBER)
    savings = await make_account(client, auth, name="Savings", account_number=NUMBER2)
    connection = await connect(client, auth)
    await read_now(client, auth, connection)
    await link(client, auth, connection, current, since="2026-12-01")
    await link(client, auth, connection, savings, since="2026-12-01", number=NUMBER2)
    [sent] = [t for t in await transactions_of(client, auth, current) if t["amount"] == "500.0000"]
    [got] = await transactions_of(client, auth, savings)
    merged = await client.post(
        f"{TX}/link-transfer", json={"expense_id": sent["id"], "income_id": got["id"]}, headers=auth
    )
    assert merged.status_code == 200, merged.text
    await read_now(client, auth, connection)
    s1 = (await entries(client))["S1"]
    assert (s1.status, str(s1.transaction_id)) == ("matched", sent["id"])
    assert [t["type"] for t in await transactions_of(client, auth, savings)] == ["transfer"]


async def test_a_salary_split_the_bank_settled_cannot_be_taken_back(
    client: AsyncClient, auth, fake_bml
):
    _, connection, made = await linked_with_rows(client, auth)
    pay = made["SARA ZAHIR"]
    await client.patch(f"{TX}/{pay['id']}", json={"category": "Salary"}, headers=auth)
    savings = await make_account(client, auth, name="Savings")
    lines = {"items": [{"target_type": "account", "target_id": savings["id"], "amount": "100"}]}
    assert (
        await client.post(f"{TX}/{pay['id']}/salary-split", json=lines, headers=auth)
    ).status_code == 200
    [plan] = await transactions_of(client, auth, savings, planned="true")
    day = plan["transaction_date"]
    fake_bml.pages[0].insert(0, entry("T5", day, -100, "Transfer Debit", "", "ME"))
    await read_now(client, auth, connection)  # its bank row settles the planned transfer
    assert (await entries(client))["T5"].status == "matched"
    resp = await client.delete(f"{TX}/{pay['id']}/salary-split", headers=auth)
    assert resp.status_code == 422, resp.text
    assert [t["planned"] for t in await transactions_of(client, auth, savings)] == [False]


async def test_a_long_account_name_keeps_the_notice_title_short(
    client: AsyncClient, auth, fake_bml
):
    await make_account(client, auth, name="A" * 200, account_number=NUMBER)
    connection = await connect(client, auth)
    await read_now(client, auth, connection)
    notices = (await client.get("/api/v1/notifications", headers=auth)).json()
    assert notices
    assert all(len(n["title"]) <= 200 for n in notices)


# --- the bank's word for each side, and the ledger kept in step ---------------------------------


async def test_a_transfer_into_a_linked_account_needs_that_banks_word_too(
    client: AsyncClient, auth, fake_bml
):
    # T4 (75 out of the current account) sent back as a transfer into the linked savings, whose
    # bank reported no 75 coming in: that would add to savings what its bank never said
    fake_bml.second = []
    current = await make_account(client, auth, account_number=NUMBER)
    savings = await make_account(client, auth, name="Savings", account_number=NUMBER2)
    connection = await connect(client, auth)
    await read_now(client, auth, connection)
    await link(client, auth, connection, savings, since="2026-12-01", number=NUMBER2)
    t4 = next(
        r
        for r in rows_from(await review(client, auth, connection, current))
        if bml_id(r["reference"]) == "T4"
    )
    sent = {**t4, "transfer_account_id": savings["id"]}
    refused = await commit(client, auth, current, [sent], profile="bml-live")
    assert refused["batch"]["imported_count"] == 0
    # both linked, and both banks report a transfer: it is one transfer, as the bank says
    await link(client, auth, connection, current, since="2026-12-15")
    fake_bml.pages[0].insert(0, entry("T5", "2026-12-15", -300, "Transfer Debit", "", "ME"))
    fake_bml.second = [entry("S5", "2026-12-15", 300, "Transfer Credit", "", "ME")]
    await read_now(client, auth, connection)
    moved = [t for t in await transactions_of(client, auth, current) if t["type"] == "transfer"]
    assert [(Decimal(t["amount"]), t["to_account"]["id"]) for t in moved] == [
        (Decimal("300"), savings["id"])
    ]


async def test_leaving_out_a_merged_transfer_leaves_out_both_bank_rows(
    client: AsyncClient, auth, fake_bml
):
    fake_bml.second = [entry("S1", "2026-12-08", 500, "Transfer Credit", "", "ME")]
    current = await make_account(client, auth, account_number=NUMBER)
    savings = await make_account(client, auth, name="Savings", account_number=NUMBER2)
    connection = await connect(client, auth)
    await read_now(client, auth, connection)
    await link(client, auth, connection, current, since="2026-12-01")
    await link(client, auth, connection, savings, since="2026-12-01", number=NUMBER2)
    [sent] = [t for t in await transactions_of(client, auth, current) if t["amount"] == "500.0000"]
    [got] = await transactions_of(client, auth, savings)
    linked = await client.post(
        f"{TX}/link-transfer", json={"expense_id": sent["id"], "income_id": got["id"]}, headers=auth
    )
    assert linked.status_code == 200, linked.text
    resp = await client.post(f"{URL}/transactions/{sent['id']}/leave-out", headers=auth)
    assert resp.status_code == 204, resp.text
    await read_now(client, auth, connection)
    kept = await entries(client)
    assert (kept["T2"].status, kept["S1"].status) == ("ignored", "ignored")
    assert await transactions_of(client, auth, savings) == []  # S1 not imported again


async def test_reading_todays_rows_again_changes_nothing(client: AsyncClient, auth, fake_bml):
    await make_account(client, auth, account_number=NUMBER)
    connection = await connect(client, auth)
    fake_bml.today = [today_row(balance=21.91)]
    await read_now(client, auth, connection)
    await read_now(client, auth, connection)
    kept = (await entries(client))["FT1\\MV2"]
    assert (kept.state, kept.changed_at, kept.balance_after) == ("today", None, Decimal("21.91"))


async def test_a_refused_scheduled_read_says_when_it_ended(client: AsyncClient, auth, fake_bml):
    await make_account(client, auth, account_number=NUMBER)
    await connect(client, auth)
    await age_refresh(client, hours=0, refresh_token="revoked", expired=True)
    await jobs.read_bank_ledgers(client.session_factory)
    after = await listed(client, auth)
    assert after["status"] == "reconnect"
    assert after["read_ended_at"] is not None


async def test_a_failed_read_leaves_a_newer_reads_outcome_alone(
    client: AsyncClient, auth, fake_bml
):
    await make_account(client, auth, account_number=NUMBER)
    connection = await connect(client, auth)
    done = await read_now(client, auth, connection)  # the newer read: it worked
    async with client.session_factory() as db:
        # an older read that began before it (no read had ended then) fails only now
        await BankLedgerService(db)._failed(
            uuid.UUID(connection["id"]), None, BankUnavailableError("BML said no")
        )
        await db.commit()
    after = await listed(client, auth)
    assert (after["last_error"], after["read_ended_at"]) == (None, done["read_ended_at"])


async def test_a_linked_account_starts_only_where_its_banks_own_import_says(
    client: AsyncClient, auth, fake_bml
):
    account = await make_account(client, auth, account_number=NUMBER, opening_amount="0")
    connection = await connect(client, auth)
    await read_now(client, auth, connection)
    await link(client, auth, connection, account, since="2026-12-20")  # nothing in it yet
    data = await review(client, auth, connection, account)
    assert data["opening_suggestion"] is None  # it could not be sent back
    skip = {**rows_from(data)[0], "skip": True}
    refused = await commit(client, auth, account, [skip], expect=422, profile="bml-live",
                           opening_amount="5000")  # fmt: skip
    assert "linked to its bank" in refused["detail"]


async def test_a_bank_row_sent_back_at_another_time_is_not_the_banks(
    client: AsyncClient, auth, fake_bml
):
    account = await make_account(client, auth, account_number=NUMBER)
    body = {"type": "expense", "amount": "500", "category": "Rent", "account_id": account["id"],
            "transaction_date": "2026-12-05", "payment_method": "bank_transfer"}  # fmt: skip
    assert (await client.post(TX, json=body, headers=auth)).status_code == 201
    connection = await connect(client, auth)
    await read_now(client, auth, connection)
    await link(client, auth, connection, account, since="2026-12-01")  # T2 waits: maybe the 500
    t2 = next(r for r in rows_from(await review(client, auth, connection, account))
              if bml_id(r["reference"]) == "T2")  # fmt: skip
    assert t2["time"] == "15:10:25"  # the bank's
    moved = await commit(client, auth, account, [{**t2, "time": "16:00:00"}], profile="bml-live")
    assert moved["batch"]["imported_count"] == 0
    kept = await commit(client, auth, account, [t2], profile="bml-live")
    assert kept["batch"]["imported_count"] == 1


async def test_an_import_takes_only_rows_of_a_bank_account_that_is_its_own(
    client: AsyncClient, auth, fake_bml
):
    # S1 is in a bank account no Maalu account has the number of, so it belongs to none yet
    fake_bml.second = [entry("S1", "2026-12-05", 500, "Transfer Credit", "", "ME")]
    current = await make_account(client, auth, account_number=NUMBER)
    connection = await connect(client, auth)
    await read_now(client, auth, connection)
    s1 = (await entries(client))["S1"]
    assert s1.account_id is None
    row = {"date": "2026-12-05", "time": None, "type": "income", "amount": "900",
           "description": "", "reference": s1.external_id, "counterparty": "ME",
           "payment_method": "bank_transfer"}  # fmt: skip
    await commit(client, auth, current, [row], profile="bml-live")  # imported as if by hand
    s1 = (await entries(client))["S1"]
    assert (s1.status, s1.account_id, s1.transaction_id) == ("new", None, None)


async def test_restoring_an_undone_imports_transaction_ties_its_row_again(
    client: AsyncClient, auth, fake_bml
):
    account = await make_account(client, auth, account_number=NUMBER)
    connection = await connect(client, auth)
    data = await fetch(client, auth, connection, account)
    made = await commit(client, auth, account, rows_from(data), profile="bml-live")
    undone = await client.delete(f"/api/v1/imports/{made['batch']['id']}", headers=auth)
    assert undone.status_code == 200, undone.text
    t4 = (await entries(client))["T4"]
    assert t4.status == "new"
    async with client.session_factory() as db:
        trashed = await db.scalar(
            select(Transaction.id).where(Transaction.import_ref == t4.external_id)
        )
    assert (await client.post(f"{TX}/{trashed}/restore", headers=auth)).status_code == 200
    t4 = (await entries(client))["T4"]
    assert (t4.status, t4.transaction_id) == ("matched", trashed)  # not waiting, before any read


async def test_an_import_under_way_skips_an_account_unlinked_since_it_began(
    client: AsyncClient, auth, fake_bml
):
    account = await make_account(client, auth, account_number=NUMBER)
    connection = await connect(client, auth)
    await read_now(client, auth, connection)
    await link(client, auth, connection, account, since="2026-12-20")  # nothing imported yet
    async with client.session_factory() as db:  # a row the bank reports after the link day
        t4 = (
            await db.scalars(select(BankEntry).where(BankEntry.external_id.startswith("T4|")))
        ).one()
        t4.happened_on = date(2026, 12, 21)
        await db.commit()
    async with client.session_factory() as reading:
        conn = await reading.get(BankConnection, uuid.UUID(connection["id"]))
        loaded = await reading.get(Account, uuid.UUID(account["id"]))  # as the read loaded it
        async with client.session_factory() as other:  # unlinked from the account page meanwhile
            assert await BankConnectionService(other).unlink_account(loaded.user_id, loaded.id)
            await other.commit()
        assert await BankLedgerService(reading)._import_account(conn, loaded) == 0
    assert (await entries(client))["T4"].status == "new"  # it waits for review


def test_settling_imported_rows_sends_their_ids_to_postgres_as_uuids():
    # seen in production, 2026-12-17: ids read back through asyncpg are its own UUID type, which
    # SQLAlchemy left untyped, so Postgres took the CASE for text and refused the whole import
    # (the tests run on SQLite, which checks no types: this compiles it for Postgres instead)
    ids = {f"T{n}|-1|": pgproto.UUID(str(uuid.uuid4())) for n in range(3)}
    stmt = _matched_update((BankEntry.user_id == uuid.uuid4(),), ids, uuid.uuid4())
    sql = str(stmt.compile(dialect=PGDialect_asyncpg()))
    then = re.findall(r"THEN (\S+)", sql)
    assert len(then) == 3
    assert all(t.endswith("::UUID") for t in then), then


# --- keeping the sign-in fresh, and the logs ---------------------------------------------------


async def age_refresh(
    client, hours: int, refresh_token: str | None = None, expired: bool = False
) -> None:
    """Pretend the stored tokens were refreshed `hours` ago (swap the refresh token, and let the
    access token run out)."""
    async with client.session_factory() as db:
        row = (await db.scalars(select(BankConnection))).one()
        creds = json.loads(decrypt_secret(row.credentials))
        creds["refreshed_at"] = (datetime.now(UTC) - timedelta(hours=hours)).isoformat()
        if refresh_token:
            creds["refresh_token"] = refresh_token
        if expired:
            creds["expires_at"] = "2000-01-01T00:00:00+00:00"
        row.credentials = encrypt_secret(json.dumps(creds))
        await db.commit()


async def test_the_worker_refreshes_only_tokens_that_are_due(client: AsyncClient, auth, fake_bml):
    await connect(client, auth)  # refreshed just now: good-1 became good-2
    assert await jobs.keep_bank_connections_fresh(client.session_factory) == 0
    await age_refresh(client, hours=13)
    assert await jobs.keep_bank_connections_fresh(client.session_factory) == 1
    creds = json.loads(decrypt_secret((await stored(client)).credentials))
    assert creds["refresh_token"] == "good-3"
    assert await jobs.keep_bank_connections_fresh(client.session_factory) == 0  # fresh again


async def test_a_refusal_in_the_worker_asks_to_reconnect(client: AsyncClient, auth, fake_bml):
    await connect(client, auth)
    await age_refresh(client, hours=13, refresh_token="revoked")
    assert await jobs.keep_bank_connections_fresh(client.session_factory) == 0
    assert (await stored(client)).status == "reconnect"
    assert await jobs.keep_bank_connections_fresh(client.session_factory) == 0  # left alone after


def test_the_keep_fresh_job_is_scheduled():
    assert any(
        p.task.name == "keep_bank_connections_fresh"
        for p in jobs.app.periodic_registry.periodic_tasks.values()
    )


async def test_a_429_with_a_count_is_waited_out_and_tried_again(monkeypatch):
    # a 429 that says how many calls are left (0) used to end the call at once, while one
    # without the count was waited out and tried again
    answers = [
        httpx.Response(429, headers={"x-ratelimit-remaining": "0"}, json={"success": False}),
        httpx.Response(200, headers={"x-ratelimit-remaining": "59"}, json={"success": True}),
    ]
    waits: list[float] = []

    async def wait(seconds: float) -> None:
        waits.append(seconds)

    monkeypatch.setattr(bml, "_sleep", wait)
    monkeypatch.setattr(bml, "_transport", httpx.MockTransport(lambda request: answers.pop(0)))
    async with bml.client() as http:
        assert await bml._get(http, "token", "/api/mobile/dashboard") == {"success": True}
    assert waits == [bml.LIMIT_WAIT_SECONDS]


async def test_a_long_token_in_a_logged_answer_is_blanked_whole():
    # the answer is cut to 600 characters for the log; cut before blanking, a 700-character token
    # lost its closing quote and most of it reached the log
    lines: list[str] = []
    handler = logging.Handler()
    handler.emit = lambda record: lines.append(record.getMessage())  # type: ignore[method-assign]
    logging.getLogger("maalu.banks").addHandler(handler)
    hooks = log_calls("bml")
    request = httpx.Request("POST", "https://bml.invalid/internetbanking/oauth/token")
    body = {"error": "invalid_request", "refresh_token": "t" * 700}
    try:
        await hooks["request"][0](request)
        await hooks["response"][0](httpx.Response(400, json=body, request=request))
    finally:
        logging.getLogger("maalu.banks").removeHandler(handler)
    text = "\n".join(lines)
    assert "invalid_request" in text
    assert "t" * 20 not in text


async def test_bank_calls_are_logged_without_tokens(client: AsyncClient, auth, fake_bml):
    lines: list[str] = []
    handler = logging.Handler()
    handler.emit = lambda record: lines.append(record.getMessage())  # type: ignore[method-assign]
    logging.getLogger("maalu.banks").addHandler(handler)
    try:
        await connect(client, auth)
        await connect(client, auth, token="wrong", expect=422)
    finally:
        logging.getLogger("maalu.banks").removeHandler(handler)
    text = "\n".join(lines)
    assert "POST /internetbanking/oauth/token -> 200" in text
    assert "GET /internetbanking/api/mobile/dashboard -> 200" in text
    assert "connected BML" in text
    assert "answered 401" in text
    assert "invalid_grant" in text  # a failure shows what BML said
    for secret in ("good-1", "good-2", "acc-good-2", "wrong"):
        assert secret not in text


async def test_the_ledger_is_in_backups_and_the_sign_in_is_not(
    client: AsyncClient, auth, signup, fake_bml
):
    account = await make_account(client, auth, account_number=NUMBER)
    connection = await connect(client, auth)
    data = await fetch(client, auth, connection, account)
    await commit(client, auth, account, rows_from(data), profile="bml-live")
    backup = (await client.get("/api/v1/backup", headers=auth)).content
    tables = json.loads(backup)["tables"]
    assert "bank_entries" in tables
    assert "bank_connections" not in tables  # the sign-in, encrypted or not
    assert b"good-2" not in backup  # never a token
    other = await signup("restore@example.com")
    resp = await client.post("/api/v1/backup/restore", content=backup, headers=other)
    assert resp.status_code == 200, resp.text
    async with client.session_factory() as db:
        by_user: dict = {}
        for e in (await db.scalars(select(BankEntry))).all():
            by_user.setdefault(e.user_id, []).append(e)
    assert sorted(len(rows) for rows in by_user.values()) == [4, 4]  # restored into the new user
    assert all(
        e.status == "matched" and e.transaction_id for rows in by_user.values() for e in rows
    )
    # each user's rows point at that user's own transactions
    assert len({e.transaction_id for rows in by_user.values() for e in rows}) == 8
