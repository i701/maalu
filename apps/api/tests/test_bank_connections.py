"""Bank connections against a fake BML (httpx.MockTransport): no request leaves the test. All
numbers, names and ids are made up."""

import json
import logging
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal

import httpx
import pytest
from app import jobs
from app.banks import bml, log_calls
from app.enums import TransactionType
from app.models import BankConnection
from app.two_factor import decrypt_secret, encrypt_secret
from httpx import AsyncClient
from sqlalchemy import select

from tests.test_imports import commit, make_account, rows_from

URL = "/api/v1/bank-connections"
NUMBER = "7730000000001"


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
        self.requests: list[str] = []
        # like BML: API calls left this minute, sent as x-ratelimit-remaining; when none are left
        # BML answers 500 "Something went wrong" with no count. None: no limit, no header.
        self.calls_left: int | None = None
        self.dashboard_down = False  # BML's dashboard answering with its HTML page
        self.dashboard_refuses = False  # ... or with a 401

    def __call__(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path.removeprefix("/internetbanking")
        self.requests.append(path)
        if path == "/oauth/token":
            form = dict(httpx.QueryParams(request.content.decode()))
            new = self.refresh_tokens.pop(form.get("refresh_token", ""), None)
            if new is None or form.get("Device-ID") != "dev-1":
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
                 "currency": "MVR", "ledgerBalance": 405.0},
                {"id": "card1", "account": "4111XXXXXXXX2222", "account_type": "Card",
                 "product": "Visa Debit", "currency": "MVR"},
            ]  # fmt: skip
            return httpx.Response(200, json={"success": True, "payload": {"dashboard": dashboard}})
        if path.startswith("/api/mobile/account/casa1/history/"):
            page = int(path.rsplit("/", 1)[1])
            history = PAGES[page - 1] if page <= len(PAGES) else []
            payload = {"totalPages": len(PAGES), "history": history}
            return httpx.Response(200, json={"success": True, "payload": payload})
        return httpx.Response(404)


@pytest.fixture
def fake_bml(monkeypatch) -> FakeBml:
    fake = FakeBml()
    monkeypatch.setattr(bml, "_transport", httpx.MockTransport(fake))
    return fake


async def connect(client, auth, token="good-1", expect=201) -> dict:
    body = {"bank": "bml", "device_id": "dev-1", "refresh_token": token}
    resp = await client.post(URL, json=body, headers=auth)
    assert resp.status_code == expect, resp.text
    return resp.json()


async def fetch(client, auth, connection, account, expect=200, **extra) -> dict:
    resp = await client.post(
        f"{URL}/{connection['id']}/preview",
        json={"account_id": account["id"], **extra},
        headers=auth,
    )
    assert resp.status_code == expect, resp.text
    return resp.json()


async def stored(client) -> BankConnection:
    async with client.session_factory() as db:
        return (await db.scalars(select(BankConnection))).one()


async def test_connecting_keeps_the_new_token_and_matches_accounts(
    client: AsyncClient, auth, fake_bml
):
    account = await make_account(client, auth, account_number=NUMBER)
    made = await connect(client, auth)
    assert made["status"] == "ok"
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


async def test_fetch_previews_new_rows_and_stops_at_what_was_imported(
    client: AsyncClient, auth, fake_bml
):
    account = await make_account(client, auth, account_number=NUMBER, opening_amount="0")
    connection = await connect(client, auth)
    data = await fetch(client, auth, connection, account)
    assert data["profile"] == "bml-live"
    assert [r["reference"] for r in data["rows"]] == ["T1", "T2", "T3", "T4"]  # oldest first
    purchase = data["rows"][-1]
    assert (purchase["time"], purchase["payment_method"]) == (None, "debit_card")
    assert Decimal(data["closing_balance"]) == Decimal("405")
    assert data["balance_matches"] is True  # 0 - 20 - 500 + 1000 - 75 is what BML holds
    await commit(client, auth, account, rows_from(data), profile="bml-live")

    fake_bml.requests.clear()
    again = await fetch(client, auth, connection, account)
    assert again["rows"] == []
    history = [p for p in fake_bml.requests if "/history/" in p]
    assert history == ["/api/mobile/account/casa1/history/1"]  # stopped at the first known row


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
    account = await make_account(client, auth, account_number=NUMBER)
    connection = await connect(client, auth)
    fake_bml.calls_left = 30
    original = fake_bml.api
    fake_bml.api = lambda path: (  # type: ignore[method-assign]
        httpx.Response(500, json={"success": False}) if "/history/" in path else original(path)
    )
    resp = await fetch(client, auth, connection, account, expect=502)
    assert "error (500)" in resp["detail"]
    assert waits == []


async def test_since_leaves_out_older_rows(client: AsyncClient, auth, fake_bml):
    account = await make_account(client, auth, account_number=NUMBER)
    connection = await connect(client, auth)
    data = await fetch(client, auth, connection, account, since="2026-12-05")
    assert [r["reference"] for r in data["rows"]] == ["T2", "T3", "T4"]


async def test_an_account_the_sign_in_does_not_reach_is_refused(
    client: AsyncClient, auth, fake_bml
):
    account = await make_account(client, auth, account_number="7730000000999")
    connection = await connect(client, auth)
    resp = await fetch(client, auth, connection, account, expect=422)
    assert "account number BML shows" in resp["detail"]


async def test_a_refused_refresh_asks_to_reconnect(client: AsyncClient, auth, fake_bml):
    account = await make_account(client, auth, account_number=NUMBER)
    connection = await connect(client, auth)
    async with client.session_factory() as db:  # the access token ran out, and BML says no
        row = (await db.scalars(select(BankConnection))).one()
        creds = json.loads(decrypt_secret(row.credentials))
        creds["expires_at"] = "2000-01-01T00:00:00+00:00"
        creds["refresh_token"] = "revoked"
        row.credentials = encrypt_secret(json.dumps(creds))
        await db.commit()
    await fetch(client, auth, connection, account, expect=422)
    listed = (await client.get(URL, headers=auth)).json()[0]
    assert listed["status"] == "reconnect"  # kept although the request failed
    assert "refresh token" in listed["last_error"]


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


async def test_a_fetch_the_limits_would_cut_short_is_refused(
    client: AsyncClient, auth, fake_bml, monkeypatch
):
    # with one page allowed and two to read, the older rows would be left out unseen
    monkeypatch.setattr("app.services.bank_connection.MAX_PAGES", 1)
    account = await make_account(client, auth, account_number=NUMBER)
    connection = await connect(client, auth)
    refused = await fetch(client, auth, connection, account, expect=422)
    assert "more new rows" in refused["detail"]
    # a later day is reached on the first page, so nothing older is left out
    data = await fetch(client, auth, connection, account, since="2026-12-13")
    assert [r["reference"] for r in data["rows"]] == ["T4"]


async def test_connections_are_private_and_can_be_removed(
    client: AsyncClient, auth, signup, fake_bml
):
    connection = await connect(client, auth)
    other = await signup("bob@example.com")
    assert (await client.delete(f"{URL}/{connection['id']}", headers=other)).status_code == 404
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
    assert (row.amount, row.reference, row.counterparty) == (Decimal("500"), "T9", "ALI AHMED")
    assert "FT9" in row.description


def test_a_purchase_takes_its_day_but_no_time():
    # the six digits after the date are a card code, not a time; the day is before the booking
    row = bml.to_row(entry("T9", "2026-05-15", -75, "Purchase", "13-05-2026 678443", "SHOP"))
    assert (row.date, row.time, row.counterparty) == (date(2026, 5, 13), None, "SHOP")
    assert row.payment_method.value == "debit_card"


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
    assert "90100000000001000" in row.description
    assert row.balance == Decimal("612.40")


def test_other_rows_fall_back_to_the_booking_date_and_a_reference():
    row = bml.to_row(entry("", "2026-05-14T00:00:00", 12.5, "Interest", "", "", reference="R1"))
    assert (row.date, row.time, row.type, row.reference) == (
        date(2026, 5, 14), None, TransactionType.INCOME, "R1"
    )  # fmt: skip
    plain = bml.to_row(entry("", "2026-05-14", -3, "Charge", "", ""))
    assert plain.reference.startswith("bml:")
    assert plain.reference == bml.to_row(entry("", "2026-05-14", -3, "Charge", "", "")).reference


def test_a_row_where_nothing_moved_is_skipped():
    assert bml.to_row(entry("T9", "2026-05-14", 0)) is None


# --- keeping the sign-in fresh, and the logs ---------------------------------------------------


async def age_refresh(client, hours: int, refresh_token: str | None = None) -> None:
    """Pretend the stored tokens were refreshed `hours` ago (and swap the refresh token)."""
    async with client.session_factory() as db:
        row = (await db.scalars(select(BankConnection))).one()
        creds = json.loads(decrypt_secret(row.credentials))
        creds["refreshed_at"] = (datetime.now(UTC) - timedelta(hours=hours)).isoformat()
        if refresh_token:
            creds["refresh_token"] = refresh_token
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
