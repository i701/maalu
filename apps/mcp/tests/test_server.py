import json
from pathlib import Path

import httpx
import pytest
from app import api_scopes
from maalu_mcp import api_base, build_server
from mcp import Client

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
