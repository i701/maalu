<!-- Keep this in step with the feature: when you change `apps/mcp`, update it here. -->

# MCP server (`apps/mcp`)

`maalu_mcp.py` is a local **stdio** MCP server (official `mcp` SDK) that lets an AI agent read your finances through the REST API with an API key. It is **read-only**: every tool is a `GET` and no money logic lives in it. Some of those `GET`s do the API's usual housekeeping, as opening the same screen would: listing subscriptions or planned transactions plans next payments (and can complete a finished subscription and trash its leftover planned rows), and listing notifications or categories or reading the budget can create missing rows.

## Setting it up

Make a key in Settings, API keys (the Viewer role covers every tool), then, from the repository root:

```bash
claude mcp add maalu -e MAALU_API_KEY=mlk_... -e MAALU_URL=https://maalu.example.com -- \
  uv run --directory "$PWD" --package maalu-mcp python apps/mcp/maalu_mcp.py
```

Claude Desktop and others take the same command, arguments and two variables in their MCP config (use the absolute repository path). `MAALU_URL` is the address you open Maalu at (the web app forwards `/api/v1`) or the API itself in development (default `http://localhost:8000`).

## Rules

- **Only the tools the key's permissions cover are offered** (`GET /whoami`, read once at start, so restart after changing a key). The API is what enforces permissions, expiry and rate limits.
- Only `mlk_` keys are accepted, never a session token. Plain http is refused except for localhost; redirects are not followed.
- Paged tools (`search_transactions`, `list_vendors`, `list_notifications`) return `{total, items}`, at most 100 rows.
- Nothing is printed to stdout, which carries the protocol.
- A new tool is a function inside `build_server` with `@tool("area:read")`. `just test-mcp` calls every tool and fails if its path or parameters are not in `openapi.json`, or its permission does not allow the path.
- `transaction_totals` needs `transactions:read`: `api_scopes.ROUTES` names `/transactions/totals`, but the route is `/transactions/summary`.

## Not built

Write tools, "needs approval", per-key limits (account allow-list, **hiding private text**: the agent sees descriptions, notes, places and account numbers), an audit log, prompts and resources, a hosted HTTP transport or OAuth, a Docker image.
