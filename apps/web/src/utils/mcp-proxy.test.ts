import { afterEach, describe, expect, it, vi } from "vitest";
import { forwardMcpRequest, MAX_BODY_BYTES } from "./key-proxy";

vi.mock("@tanstack/react-start/server", () => ({ getRequestIP: () => "203.0.113.7" }));

const post = (authorization: string) =>
	new Request("https://maalu.example/mcp", {
		method: "POST",
		headers: { authorization, "mcp-method": "tools/list", cookie: "session=x" },
		body: "{}",
	});

afterEach(() => {
	vi.unstubAllGlobals();
});

describe("forwardMcpRequest", () => {
	it("refuses anything but an API key without calling the server", async () => {
		const upstream = vi.fn<typeof fetch>();
		vi.stubGlobal("fetch", upstream);

		const response = await forwardMcpRequest(post(`Bearer ${"s".repeat(43)}`));

		expect(response.status).toBe(401);
		expect(upstream).not.toHaveBeenCalled();
	});

	it("passes on the key, the MCP headers and the caller, and nothing else", async () => {
		const upstream = vi.fn<typeof fetch>().mockResolvedValue(new Response("{}"));
		vi.stubGlobal("fetch", upstream);

		await forwardMcpRequest(post("Bearer mlk_abc"));

		expect(upstream.mock.calls[0]?.[1]?.headers).toStrictEqual({
			Authorization: "Bearer mlk_abc",
			"content-type": "text/plain;charset=UTF-8",
			"mcp-method": "tools/list",
			"X-Forwarded-For": "203.0.113.7",
		});
	});

	it("stops reading a body past the limit", async () => {
		const upstream = vi.fn<typeof fetch>();
		vi.stubGlobal("fetch", upstream);
		const cancel = vi.fn<() => void>();
		// never ends, so only a reader that gives up at the limit can answer
		const body = new ReadableStream({
			pull: (controller) => controller.enqueue(new Uint8Array(MAX_BODY_BYTES / 4)),
			cancel,
		});
		const init = {
			method: "POST",
			headers: { authorization: "Bearer mlk_abc" },
			body,
			duplex: "half",
		};

		const response = await forwardMcpRequest(new Request("https://maalu.example/mcp", init));

		expect(response.status).toBe(413);
		expect(cancel).toHaveBeenCalled();
		expect(upstream).not.toHaveBeenCalled();
	});

	it("says 503 when the MCP server is not there", async () => {
		vi.stubGlobal("fetch", vi.fn<typeof fetch>().mockRejectedValue(new TypeError("refused")));

		const response = await forwardMcpRequest(post("Bearer mlk_abc"));

		expect(response.status).toBe(503);
	});
});
