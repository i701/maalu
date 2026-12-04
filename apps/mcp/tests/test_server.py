import json
from pathlib import Path

import httpx
import httpx2
import pytest
from app import api_scopes
from app.schemas.transaction import TransactionCreate
from maalu_mcp import api_base, build_server, http_app
from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from mcp_types import ElicitResult

OPENAPI = json.loads((Path(__file__).parents[2] / "web" / "openapi.json").read_text())
SPEC, SCHEMAS = OPENAPI["paths"], OPENAPI["components"]["schemas"]
ID = "00000000-0000-0000-0000-000000000001"
# every argument any tool takes, so each call sends all the query parameters and fields it can
ARGS = {
    "amount": "12.50",
    "transaction_date": "2026-01-02",
    "transaction_time": "13:45",
    "category": "Food",
    "payment_method": "cash",
    "description": "x",
    "vendor_name": "x",
    "card_id": ID,
    "to_account_id": ID,
    "to_amount": "3",
    "currency": "USD",
    "exchange_rate": "15.42",
    "base_amount": "154.20",
    "tags": ["x"],
    "splits": [{"name": "Eggs", "category": "Food", "amount": "12.50"}],
    "planned": True,
    "q": "x",
    "on": "2026-01-01",
    "to": "2026-01-31",
    "date_from": "2026-01-01",
    "date_to": "2026-01-31",
    "transaction_type": "expense",
    "account_id": ID,
    "category_id": ID,
    "vendor_id": ID,
    "tag_id": ID,
    "kind": "need",
    "status": "active",
    "transaction_id": ID,
    "request_id": ID,
    "min_amount": 1,
    "max_amount": 2,
}

# where a shared argument name means something else for one tool
ARGS_FOR = {"list_my_requests": {"status": "pending"}}


def server_with(scopes, handler, app_url=None):
    client = httpx.AsyncClient(
        base_url="http://localhost/api/v1/", transport=httpx.MockTransport(handler)
    )
    return build_server(client, set(scopes), app_url)


def operation_for(request: httpx.Request) -> dict:
    """The API's operation for a request, its ids matched against the paths' `{...}` parts."""
    sent, method = request.url.path.split("/"), request.method.lower()
    for template, operations in SPEC.items():
        parts = template.split("/")
        same = len(parts) == len(sent) and all(
            p == s or (p.startswith("{") and s == ID) for p, s in zip(parts, sent, strict=True)
        )
        if same and method in operations:
            return operations[method]
    raise AssertionError(f"no {request.method} {request.url.path} in openapi.json")


def body_fields(operation: dict) -> set[str] | None:
    """The fields the body may have, or None for a free-form one (changing a request)."""
    schema = operation["requestBody"]["content"]["application/json"]["schema"]
    ref = next((s["$ref"] for s in [schema, *schema.get("anyOf", [])] if "$ref" in s), None)
    return set(SCHEMAS[ref.rsplit("/", 1)[1]]["properties"]) if ref else None


@pytest.mark.parametrize("scope", sorted(api_scopes.ALL_SCOPES))
async def test_every_tool_matches_the_api_and_its_permission(scope):
    seen: list[httpx.Request] = []

    def handler(request):
        seen.append(request)
        return httpx.Response(200, json=[])

    async with Client(server_with([scope], handler)) as client:
        for tool in (await client.list_tools()).tools:
            given = ARGS | ARGS_FOR.get(tool.name, {})
            args = {k: v for k, v in given.items() if k in tool.input_schema.get("properties", {})}
            result = await client.call_tool(tool.name, args)
            assert not result.is_error, (tool.name, result.content)
            request = seen[-1]
            path = api_scopes.strip_prefix(request.url.path)
            assert api_scopes.allowed({scope}, request.method, path), (tool.name, path)
            operation = operation_for(request)
            known = {p["name"] for p in operation.get("parameters", [])}
            assert set(request.url.params) <= known, tool.name
            if request.content and (fields := body_fields(operation)) is not None:
                assert set(json.loads(request.content)) <= fields, tool.name


async def test_only_the_keys_tools_are_offered_and_writes_are_marked():
    async with Client(server_with(["budget:read", "transactions:write"], None)) as client:
        tools = {t.name: t.annotations for t in (await client.list_tools()).tools}
    writes = {"add_transaction", "update_transaction", "post_planned_transaction"}
    asks = {"list_my_requests", "transaction_defaults", "change_my_request"}
    assert set(tools) == {"get_budget", *asks, *writes}
    assert tools["list_my_requests"].read_only_hint
    assert tools["transaction_defaults"].read_only_hint
    assert tools["get_budget"].read_only_hint
    assert not any(tools[name].read_only_hint for name in writes)
    assert not tools["add_transaction"].destructive_hint
    assert tools["update_transaction"].destructive_hint


async def test_a_write_sends_money_as_a_string_and_leaves_out_what_was_not_given():
    seen: list[httpx.Request] = []

    def handler(request):
        if request.url.path.endswith("/whoami"):
            return httpx.Response(200, json={"defaults": {}})  # no default account set
        seen.append(request)
        return httpx.Response(202, json={"id": ID, "status": "pending"})  # held for approval

    args = {
        "transaction_type": "expense",
        "amount": "12.50",
        "transaction_date": "2026-01-02",
        "category": "Food",
        "payment_method": "cash",
    }
    async with Client(server_with(["transactions:write"], handler)) as client:
        result = await client.call_tool("add_transaction", args)
    assert not result.is_error, result.content
    assert json.loads(result.content[0].text)["status"] == "pending"
    assert (seen[0].method, seen[0].url.path) == ("POST", "/api/v1/transactions")
    assert json.loads(seen[0].content) == {
        "type": "expense",
        "amount": "12.50",
        "transaction_date": "2026-01-02",
        "category": "Food",
        "payment_method": "cash",
        "planned": False,
    }
    TransactionCreate.model_validate_json(seen[0].content)  # what the API itself will accept


async def test_an_expense_with_no_account_starts_in_the_default_one():
    seen: list[httpx.Request] = []
    start = {"account_id": ID, "account_name": "Wallet", "payment_method": "cash"}

    def handler(request):
        if request.url.path.endswith("/whoami"):
            return httpx.Response(200, json={"defaults": start})
        seen.append(request)
        return httpx.Response(202, json={"id": ID, "status": "pending"})

    args = {
        "transaction_type": "expense",
        "amount": "5",
        "transaction_date": "2026-01-02",
        "category": "Food",
    }
    async with Client(server_with(["transactions:write"], handler)) as client:
        assert not (await client.call_tool("add_transaction", args)).is_error
        sent = json.loads(seen[-1].content)
        assert (sent["account_id"], sent["payment_method"]) == (ID, "cash")
        # what the user said wins over the defaults
        await client.call_tool("add_transaction", {**args, "payment_method": "debit_card"})
        assert json.loads(seen[-1].content)["payment_method"] == "debit_card"
        await client.call_tool("add_transaction", {**args, "card_id": ID})
        assert "account_id" not in json.loads(seen[-1].content)


async def test_a_write_says_where_the_user_approves_it():
    def handler(request):
        return httpx.Response(202, json={"id": ID, "status": "pending"})

    server = server_with(["transactions:write"], handler, "https://maalu.example/")
    async with Client(server) as client:
        result = await client.call_tool("post_planned_transaction", {"transaction_id": ID})
    asked = json.loads(result.content[0].text)
    assert asked == {"id": ID, "status": "pending", "approve_at": "https://maalu.example/pending"}


OTHER = "00000000-0000-0000-0000-000000000002"


def asking_api(seen):
    """An API with a default account (Wallet, cash) and another account (BML)."""
    start = {
        "account_id": ID,
        "account_name": "Wallet",
        "currency": "MVR",
        "payment_method": "cash",
    }

    def handler(request):
        if request.url.path.endswith("/whoami"):
            return httpx.Response(200, json={"defaults": start})
        accounts = [
            {"id": ID, "name": "Wallet", "currency": "MVR"},
            {"id": OTHER, "name": "BML", "currency": "MVR"},
        ]
        if request.url.path.endswith("/accounts"):
            return httpx.Response(200, json=accounts)
        if "/accounts/" in request.url.path:
            return httpx.Response(
                200, json=next(a for a in accounts if a["id"] in request.url.path)
            )
        seen.append(request)
        return httpx.Response(202, json={"id": ID, "status": "pending"})

    return handler


NEW = {
    "transaction_type": "expense",
    "amount": "120",
    "transaction_date": "2026-01-02",
    "category": "Food",
    "vendor_name": "Cafe",
}


# legacy: the 2025 protocol, asked mid-call; auto: 2026-07-28, asked with an input-required answer
@pytest.mark.parametrize("mode", ["legacy", "auto"])
async def test_an_app_that_shows_forms_is_asked_with_the_defaults_filled_in(mode):
    seen: list[httpx.Request] = []
    asked = []

    async def user(context, params):
        asked.append(params)
        return ElicitResult(
            action="accept",
            content={"account": "BML", "paid_by": "Debit card", "date": "2026-01-03"},
        )

    server = server_with(["transactions:write", "accounts:read"], asking_api(seen))
    async with Client(server, mode=mode, elicitation_callback=user) as client:
        assert json.loads((await client.call_tool("transaction_defaults", {})).content[0].text)[
            "asks_user"
        ]
        result = await client.call_tool("add_transaction", NEW)
    assert not result.is_error, result.content
    form = asked[0].requested_schema["properties"]
    assert asked[0].message == "Add this expense to Maalu? MVR 120, Food at Cafe."
    assert (form["account"]["default"], form["account"]["enum"]) == ("Wallet", ["Wallet", "BML"])
    assert (form["paid_by"]["default"], form["date"]["default"]) == ("Cash", "2026-01-02")
    sent = json.loads(seen[-1].content)
    assert (sent["account_id"], sent["payment_method"]) == (OTHER, "debit_card")
    assert sent["transaction_date"] == "2026-01-03"


async def test_a_declined_form_sends_nothing_and_an_account_given_is_not_asked():
    seen: list[httpx.Request] = []

    async def user(context, params):
        return ElicitResult(action="decline")

    server = server_with(["transactions:write", "accounts:read"], asking_api(seen))
    async with Client(server, mode="legacy", elicitation_callback=user) as client:
        result = await client.call_tool("add_transaction", NEW)
        assert result.is_error
        assert "wants to change something" in result.content[0].text
        assert not seen
        assert not (await client.call_tool("add_transaction", {**NEW, "account_id": ID})).is_error
        assert len(seen) == 1
        # a method the user gave is kept as it is: nothing to ask
        paid = await client.call_tool("add_transaction", {**NEW, "payment_method": "debit_card"})
        assert not paid.is_error
        assert json.loads(seen[-1].content)["payment_method"] == "debit_card"


async def test_an_account_gone_while_the_user_answered_is_never_swapped_for_another():
    seen: list[httpx.Request] = []
    looks: list[httpx.Request] = []
    api = asking_api(seen)

    def handler(request):
        if request.url.path.endswith("/accounts"):
            looks.append(request)
            if len(looks) > 1:  # BML was deleted before the answer came back
                return httpx.Response(200, json=[{"id": ID, "name": "Wallet", "currency": "MVR"}])
        return api(request)

    async def user(context, params):
        return ElicitResult(
            action="accept", content={"account": "BML", "paid_by": "Cash", "date": "2026-01-03"}
        )

    server = server_with(["transactions:write", "accounts:read"], handler)
    async with Client(server, mode="legacy", elicitation_callback=user) as client:
        result = await client.call_tool("add_transaction", NEW)
    assert result.is_error
    assert "BML is no longer there" in result.content[0].text
    assert not seen  # nothing sent, not even to the default account


async def test_the_default_left_as_it_was_stays_that_account_whatever_its_name():
    seen: list[httpx.Request] = []
    twins = [  # the default is the second of two accounts named alike
        {"id": OTHER, "name": "Wallet", "currency": "MVR"},
        {"id": ID, "name": "Wallet", "currency": "MVR"},
    ]
    api = asking_api(seen)

    def handler(request):
        if request.url.path.endswith("/accounts"):
            return httpx.Response(200, json=twins)
        return api(request)

    async def user(context, params):
        return ElicitResult(
            action="accept", content={"account": "Wallet", "paid_by": "Cash", "date": "2026-01-02"}
        )

    server = server_with(["transactions:write", "accounts:read"], handler)
    async with Client(server, mode="legacy", elicitation_callback=user) as client:
        assert not (await client.call_tool("add_transaction", NEW)).is_error
    assert json.loads(seen[-1].content)["account_id"] == ID


async def test_a_move_to_another_account_takes_its_currency():
    seen: list[httpx.Request] = []

    def handler(request):
        seen.append(request)
        if request.url.path.endswith(f"/accounts/{OTHER}"):
            return httpx.Response(200, json={"id": OTHER, "currency": "USD"})
        return httpx.Response(202, json={"id": ID, "status": "pending"})

    move = {"transaction_id": ID, "account_id": OTHER, "exchange_rate": "15.42"}
    async with Client(server_with(["transactions:write", "accounts:read"], handler)) as client:
        assert not (await client.call_tool("update_transaction", move)).is_error
    assert json.loads(seen[-1].content)["currency"] == "USD"


async def test_hosted_asks_only_on_the_protocol_that_needs_no_open_connection():
    asked = []

    async def user(context, params):
        asked.append(params)
        return ElicitResult(
            action="accept", content={"account": "BML", "paid_by": "Cash", "date": "2026-01-03"}
        )

    seen: list[httpx.Request] = []
    sub = asking_api(seen)

    def api(request):
        if request.url.path.endswith("/whoami"):
            scopes = {"scopes": ["transactions:write", "accounts:read"]}
            return httpx.Response(200, json=scopes | json.loads(sub(request).content))
        return sub(request)

    async with hosted(api) as http:
        http.headers["Authorization"] = "Bearer mlk_x"
        for mode in ["legacy", "auto"]:
            transport = streamable_http_client("https://maalu.example/mcp", http_client=http)
            async with Client(transport, mode=mode, elicitation_callback=user) as client:
                answer = await client.call_tool("transaction_defaults", {})
                assert json.loads(answer.content[0].text)["asks_user"] == (mode == "auto")
                assert not (await client.call_tool("add_transaction", NEW)).is_error
    # 2025: no capabilities reach a stateless server, so the defaults went as they were
    assert json.loads(seen[0].content)["account_id"] == ID
    # 2026: asked, and the answer came back in a later request, read by another server
    assert len(asked) == 1
    assert json.loads(seen[1].content)["account_id"] == OTHER


async def test_an_account_in_another_currency_gets_the_days_market_rate():
    seen: list[httpx.Request] = []
    start = {"account_id": ID, "currency": "USD", "base_currency": "MVR", "payment_method": "cash"}

    def handler(request):
        if request.url.path.endswith("/whoami"):
            return httpx.Response(200, json={"defaults": start})
        seen.append(request)
        if request.url.path.endswith("/currencies/rate"):
            return httpx.Response(200, json={"rate": "15.42"})
        return httpx.Response(202, json={"id": ID, "status": "pending"})

    async with Client(server_with(["transactions:write"], handler)) as client:
        assert not (await client.call_tool("add_transaction", NEW)).is_error
        rate, sent = seen[-2], json.loads(seen[-1].content)
        assert dict(rate.url.params) == {"base": "USD", "quote": "MVR", "on": "2026-01-02"}
        assert (sent["account_id"], sent["exchange_rate"]) == (ID, "15.42")
        # a rate the agent gives is kept
        await client.call_tool("add_transaction", {**NEW, "exchange_rate": "15.5"})
        assert json.loads(seen[-1].content)["exchange_rate"] == "15.5"


@pytest.mark.parametrize(
    ("given", "looked_up", "found"),
    [
        ({"account_id": ID}, f"/accounts/{ID}", {"currency": "USD"}),
        ({"card_id": ID}, f"/cards/{ID}", {"account": {"currency": "USD"}}),
    ],
)
async def test_an_account_or_card_given_in_another_currency_gets_the_rate_too(
    given, looked_up, found
):
    seen: list[httpx.Request] = []

    def handler(request):
        if request.url.path.endswith("/whoami"):
            return httpx.Response(200, json={"defaults": {"base_currency": "MVR"}})
        seen.append(request)
        if request.url.path.endswith(looked_up):
            return httpx.Response(200, json=found)
        if request.url.path.endswith("/currencies/rate"):
            return httpx.Response(200, json={"rate": "15.42"})
        return httpx.Response(202, json={"id": ID, "status": "pending"})

    server = server_with(["transactions:write", "accounts:read"], handler)
    async with Client(server) as client:
        assert not (await client.call_tool("add_transaction", {**NEW, **given})).is_error
    assert json.loads(seen[-1].content)["exchange_rate"] == "15.42"
    # a key that can't read accounts sends it as it is, and the API says if a rate is needed
    seen.clear()
    async with Client(server_with(["transactions:write"], handler)) as client:
        assert not (await client.call_tool("add_transaction", {**NEW, **given})).is_error
    assert [r.url.path for r in seen] == ["/api/v1/transactions"]


async def test_a_change_to_a_waiting_request_sends_only_what_changes():
    seen: list[httpx.Request] = []

    def handler(request):
        seen.append(request)
        return httpx.Response(202, json={"id": OTHER, "status": "pending"})

    async with Client(server_with(["transactions:write"], handler)) as client:
        result = await client.call_tool("change_my_request", {"request_id": ID, "amount": "20"})
    assert json.loads(result.content[0].text) == {"id": OTHER, "status": "pending"}
    assert (seen[0].method, seen[0].url.path) == ("PATCH", f"/api/v1/approvals/mine/{ID}")
    assert json.loads(seen[0].content) == {"amount": "20"}


async def test_a_change_to_another_account_takes_its_currency():
    seen: list[httpx.Request] = []

    def handler(request):
        seen.append(request)
        if request.url.path.endswith(f"/accounts/{OTHER}"):
            return httpx.Response(200, json={"id": OTHER, "currency": "USD"})
        return httpx.Response(202, json={"id": OTHER, "status": "pending"})

    change = {"request_id": ID, "account_id": OTHER, "exchange_rate": "15.42"}
    async with Client(server_with(["transactions:write", "accounts:read"], handler)) as client:
        assert not (await client.call_tool("change_my_request", change)).is_error
    assert json.loads(seen[-1].content)["currency"] == "USD"


async def test_a_receipt_with_items_is_sent_as_its_lines():
    seen: list[httpx.Request] = []

    def handler(request):
        if request.url.path.endswith("/whoami"):
            return httpx.Response(200, json={"defaults": {}})
        seen.append(request)
        return httpx.Response(202, json={"id": ID, "status": "pending"})

    items = [
        {"name": "Eggs", "amount": "10", "category": "Food"},
        {"name": "Headphones", "amount": "40", "category": "Gadgets", "quantity": "1"},
    ]
    receipt = {
        "transaction_type": "expense",
        "amount": "50",
        "transaction_date": "2026-01-02",
        "payment_method": "cash",
        "splits": items,
    }
    async with Client(server_with(["transactions:write"], handler)) as client:
        assert not (await client.call_tool("add_transaction", receipt)).is_error
    sent = json.loads(seen[0].content)
    assert sent["splits"] == items  # money as strings, nothing that was not given
    assert "category" not in sent  # the biggest item's
    TransactionCreate.model_validate_json(seen[0].content)  # what the API itself will accept


async def test_the_form_names_the_items_of_a_receipt():
    asked = []

    async def user(context, params):
        asked.append(params.message)
        return ElicitResult(action="decline")

    receipt = {
        **NEW,
        "category": None,
        "splits": [
            {"name": "Eggs", "amount": "60", "category": "Food"},
            {"name": "Tea", "amount": "60", "category": "Drinks"},
        ],
    }
    server = server_with(["transactions:write", "accounts:read"], asking_api([]))
    async with Client(server, mode="legacy", elicitation_callback=user) as client:
        await client.call_tool("add_transaction", receipt)
    assert asked == ["Add this expense to Maalu? MVR 120, 2 items at Cafe."]


async def test_a_page_is_capped_and_carries_the_total():
    def handler(request):
        assert request.url.params["limit"] == "100"
        return httpx.Response(200, json=[{"id": ID}], headers={"X-Total-Count": "250"})

    async with Client(server_with(["transactions:read"], handler)) as client:
        result = await client.call_tool("search_transactions", {"limit": 9999})
        assert json.loads(result.content[0].text) == {"total": 250, "items": [{"id": ID}]}


async def test_a_refusal_reaches_the_agent():
    def handler(request):
        return httpx.Response(403, json={"detail": "no permission budget:read"})

    async with Client(server_with(["budget:read"], handler)) as client:
        result = await client.call_tool("get_budget", {})
        assert result.is_error
        assert "403: no permission budget:read" in result.content[0].text


@pytest.mark.parametrize(
    ("url", "base"),
    [
        ("https://maalu.example/", "https://maalu.example/api/v1"),
        ("http://localhost:8000/api/v1", "http://localhost:8000/api/v1"),
    ],
)
def test_api_base(url, base):
    assert api_base(url) == base


@pytest.mark.parametrize("url", ["http://maalu.example", "maalu.example", "ftp://localhost"])
def test_the_key_never_goes_out_in_the_clear(url):
    with pytest.raises(ValueError, match="https"):
        api_base(url)


def hosted(api_handler) -> httpx2.AsyncClient:
    app = http_app("http://api:8000/api/v1/", httpx.MockTransport(api_handler))
    return httpx2.AsyncClient(transport=httpx2.ASGITransport(app), base_url="https://maalu.example")


async def test_hosted_serves_each_key_its_own_tools_with_that_key():
    scopes = {"Bearer mlk_budget": ["budget:read"], "Bearer mlk_goals": ["goals:read"]}
    seen: list[httpx.Request] = []

    def api(request):
        seen.append(request)
        if request.url.path.endswith("/whoami"):
            return httpx.Response(200, json={"scopes": scopes[request.headers["authorization"]]})
        return httpx.Response(200, json=[])

    for key, tool in [("Bearer mlk_budget", "get_budget"), ("Bearer mlk_goals", "list_goals")]:
        async with hosted(api) as http:
            http.headers.update({"Authorization": key, "X-Forwarded-For": "203.0.113.7"})
            transport = streamable_http_client("https://maalu.example/mcp", http_client=http)
            async with Client(transport) as client:
                assert [t.name for t in (await client.list_tools()).tools] == [tool]
                assert not (await client.call_tool(tool, {})).is_error
        assert seen[-1].headers["authorization"] == key
        assert seen[-1].headers["x-forwarded-for"] == "203.0.113.7"


@pytest.mark.parametrize("auth", [None, "Bearer a-session-token", "Basic mlk_x"])
async def test_hosted_refuses_without_a_key_before_calling_the_api(auth):
    async with hosted(None) as http:
        headers = {"Authorization": auth} if auth else {}
        response = await http.post("/mcp", json={}, headers=headers)
        assert response.status_code == 401


async def test_hosted_passes_on_the_apis_refusal():
    def api(request):
        return httpx.Response(401, json={"detail": "Invalid, expired or deleted API key"})

    async with hosted(api) as http:
        response = await http.post("/mcp", json={}, headers={"Authorization": "Bearer mlk_gone"})
        assert response.status_code == 401
        assert "deleted API key" in response.json()["detail"]


def test_hosted_may_call_the_api_over_the_private_network():
    assert api_base("http://api:8000", internal=True) == "http://api:8000/api/v1"
