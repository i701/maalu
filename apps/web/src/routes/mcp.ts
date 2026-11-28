import { createFileRoute } from "@tanstack/react-router";
import { forwardMcpRequest } from "#/utils/key-proxy";

/**
 * `/mcp` on the web address: where an AI app (a Claude connector) reaches the MCP server, with
 * `Authorization: Bearer mlk_...`. See `forwardMcpRequest` in `utils/key-proxy.ts`.
 */
const handle = ({ request }: { request: Request }) => forwardMcpRequest(request);

export const Route = createFileRoute("/mcp")({
	server: {
		handlers: {
			GET: handle,
			POST: handle,
			DELETE: handle,
		},
	},
});
