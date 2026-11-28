<!-- Keep this in step with the feature: when you change `apps/mcp`, update it here. -->

# MCP server (`apps/mcp`)

`maalu_mcp.py` is an MCP server (official `mcp` SDK), run locally over **stdio** or hosted over **HTTP**, that lets an AI agent read your finances through the REST API with an API key. It is **read-only**: every tool is a `GET` and no money logic lives in it. Some of those `GET`s do the API's usual housekeeping, as opening the same screen would: listing subscriptions or planned transactions plans next payments (and can complete a finished subscription and trash its leftover planned rows), and listing notifications or categories or reading the budget can create missing rows.

## Setting it up

Make a key in Settings, API keys (the Viewer role covers every tool), then, from the repository root:

```bash
claude mcp add maalu -e MAALU_API_KEY=mlk_... -e MAALU_URL=https://maalu.example.com -- \
  uv run --directory "$PWD" --package maalu-mcp python apps/mcp/maalu_mcp.py
```

Claude Desktop and others take the same command, arguments and two variables in their MCP config (use the absolute repository path). `MAALU_URL` is the address you open Maalu at (the web app forwards `/api/v1`) or the API itself in development (default `http://localhost:8000`).

## Hosted (a connector in the Claude app)

`docker-compose.prod.yml` runs it as the `mcp` service (the API image, `--http`, port 8200, not published). The web app forwards `https://<your maalu>/mcp` to it (`routes/mcp.ts`, `forwardMcpRequest`; `MCP_URL`). In claude.ai, Customize, Connectors, add a custom connector: that address, **No sign-in**, and a request header `Authorization` with the value `Bearer mlk_...`.

**On Team and Enterprise plans that header is shared:** everyone who uses the connector sends the same key and can read whatever it permits. Give it a key limited to what all of them may see, or do not add it to a shared workspace.

- Every request needs its own `mlk_` key; the server stores none. It asks `/whoami`, builds a server holding that key's tools, answers and drops it (stateless, JSON answers, `POST` only), so a changed permission applies at once.
- Local testing only: `just dev-api`, `just dev-mcp`, `just dev-web`, then `http://localhost:3000/mcp`. The Claude app connects from Anthropic's cloud and cannot reach `localhost`; give a connector the public `https://` address.
- No OAuth: a client that cannot send a header cannot connect.

## Rules

- **Only the tools the key's permissions cover are offered** (`GET /whoami`; over stdio it is read once at start, so restart after changing a key). The API is what enforces permissions, expiry and rate limits.
- Only `mlk_` keys are accepted, never a session token. Over stdio, plain http is refused except for localhost; redirects are not followed.
- Paged tools (`search_transactions`, `list_vendors`, `list_notifications`) return `{total, items}`, at most 100 rows.
- Nothing is printed to stdout, which carries the protocol.
- A new tool is a function inside `build_server` with `@tool("area:read")`. `just test-mcp` calls every tool and fails if its path or parameters are not in `openapi.json`, or its permission does not allow the path.

## Not built

Write tools, "needs approval", per-key limits (account allow-list, **hiding private text**: the agent sees descriptions, notes, places and account numbers), an audit log, prompts and resources, OAuth.
