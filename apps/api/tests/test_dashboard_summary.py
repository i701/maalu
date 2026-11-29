from httpx import AsyncClient

SUMMARY = "/api/v1/stats/dashboard-summary"
ACC = "/api/v1/accounts"


async def spend(client, auth, account, category, amount, day, kind="expense"):
    res = await client.post(
        "/api/v1/transactions",
        json={
            "type": kind,
            "amount": amount,
            "payment_method": "cash",
            "category": category,
            "account_id": account,
            "transaction_date": day,
        },
        headers=auth,
    )
    assert res.status_code == 201, res.text


async def account(client, auth, **extra) -> dict:
    body = {"name": "Main", "group": "accounts", "currency": "MVR", **extra}
    res = await client.post(ACC, json=body, headers=auth)
    assert res.status_code == 201, res.text
    return res.json()


async def test_a_month_against_the_rule_and_the_month_before(client: AsyncClient, auth):
    acc = (await account(client, auth))["id"]
    for name, kind in (("Food", "need"), ("Games", "want")):
        await client.post("/api/v1/categories", json={"name": name, "kind": kind}, headers=auth)
    await spend(client, auth, acc, "Food", "1000", "2026-02-28")
    await spend(client, auth, acc, "Pay", "10000", "2026-03-01", "income")
    await spend(client, auth, acc, "Food", "5000", "2026-03-02")
    await spend(client, auth, acc, "Games", "3500", "2026-03-31")
    await spend(client, auth, acc, "Misc", "500", "2026-03-10")

    got = (await client.get(SUMMARY, params={"on": "2026-03-15"}, headers=auth)).json()

    assert (got["date_from"], got["date_to"]) == ("2026-03-01", "2026-03-31")
    assert (got["income"], got["spending"], got["kept"]) == (
        "10000.0000",
        "9000.0000",
        "1000.0000",
    )
    assert got["previous_spending"] == "1000.0000"
    assert got["spending_change_percent"] == 800.0
    assert [(k["kind"], k["share_percent"]) for k in got["needs_and_wants"]] == [
        ("need", 55.6),
        ("want", 38.9),
        ("unsorted", 5.6),
    ]
    assert [(r["key"], r["percent_of_income"], r["status"]) for r in got["rule"]["rows"]] == [
        ("need", 50.0, "on"),
        ("want", 35.0, "over"),
        ("save", 10.0, "below"),
    ]
    assert got["rule"]["unsorted"] == {"amount": "500.0000", "percent_of_income": 5.0}


async def test_a_target_just_missed_is_not_rounded_into_on_target(client: AsyncClient, auth):
    acc = (await account(client, auth))["id"]
    await client.post("/api/v1/categories", json={"name": "Food", "kind": "need"}, headers=auth)
    await spend(client, auth, acc, "Pay", "10000", "2026-03-01", "income")
    await spend(client, auth, acc, "Food", "5004", "2026-03-02")
    await spend(client, auth, acc, "Misc", "3000", "2026-03-03")  # leaves 1996 kept

    got = (await client.get(SUMMARY, params={"on": "2026-03-01"}, headers=auth)).json()

    rows = {r["key"]: (r["percent_of_income"], r["status"]) for r in got["rule"]["rows"]}
    assert (rows["need"], rows["save"]) == ((50.0, "over"), (20.0, "below"))


async def test_an_empty_month_has_no_rule_or_change(client: AsyncClient, auth):
    got = (await client.get(SUMMARY, params={"on": "2026-01-10"}, headers=auth)).json()
    assert got["rule"] is None
    assert got["needs_and_wants"] == []
    assert got["spending_change_percent"] is None
    assert got["previous_spending"] in ("0", "0.0000")


async def test_it_only_counts_your_own_money(client: AsyncClient, signup):
    alice, bob = await signup("a@example.com"), await signup("b@example.com")
    acc = (await account(client, alice))["id"]
    await spend(client, alice, acc, "Food", "10", "2026-03-01")
    got = (await client.get(SUMMARY, params={"on": "2026-03-01"}, headers=bob)).json()
    assert got["needs_and_wants"] == []


async def test_an_account_says_how_much_of_its_credit_is_used(client: AsyncClient, auth):
    card = await account(client, auth, group="card", opening_amount="-125", credit_limit="1000")
    assert (card["credit_owed"], card["credit_used_percent"]) == ("125.0000", 13)
    zero = await account(
        client, auth, name="Closed", group="card", opening_amount="-5", credit_limit="0"
    )
    assert (zero["credit_owed"], zero["credit_used_percent"]) == ("5.0000", None)
    plain = await account(client, auth, name="Cash")
    assert (plain["credit_owed"], plain["credit_used_percent"]) == (None, None)
