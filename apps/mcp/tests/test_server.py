import json
from pathlib import Path

import httpx
import httpx2
import pytest
from app import api_scopes
from maalu_mcp import api_base, build_server, http_app
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

SPEC = json.loads((Path(__file__).parents[2] / "web" / "openapi.json").read_text())["paths"]
ID = "00000000-0000-0000-0000-000000000001"
# every argument any tool takes, so each call sends all the query parameters it can
ARGS = {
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
    "min_amount": 1,
    "max_amount": 2,
}


def server_with(scopes, handler):
    client = httpx.AsyncClient(
        base_url="http://localhost/api/v1/", transport=httpx.MockTransport(handler)
    )
    return build_server(client, set(scopes))


def spec_for(path: str) -> dict:
    return SPEC[path.replace(ID, "{transaction_id}")]["get"]


@pytest.mark.parametrize("scope", sorted(s for s in api_scopes.ALL_SCOPES if s.endswith(":read")))
async def test_every_tool_matches_the_api_and_its_permission(scope):
    seen: list[httpx.Request] = []

    def handler(request):
        seen.append(request)
        return httpx.Response(200, json=[])

    async with Client(server_with([scope], handler)) as client:
        for tool in (await client.list_tools()).tools:
            args = {k: v for k, v in ARGS.items() if k in tool.input_schema.get("properties", {})}
            result = await client.call_tool(tool.name, args)
            assert not result.is_error, (tool.name, result.content)
            request = seen[-1]
            assert request.method == "GET"
            assert api_scopes.allowed({scope}, "GET", api_scopes.strip_prefix(request.url.path)), (
                tool.name,
                request.url.path,
            )
            known = {p["name"] for p in spec_for(request.url.path).get("parameters", [])}
            assert set(request.url.params) <= known, tool.name


async def test_only_the_keys_tools_are_offered():
    async with Client(server_with(["budget:read", "transactions:write"], None)) as client:
        assert [t.name for t in (await client.list_tools()).tools] == ["get_budget"]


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
