import { createServerFn } from "@tanstack/react-start";
import { z } from "zod";
import type { Approval } from "#/types/api";
import { apiRequest } from "./api";
import { createSchema } from "./transactions";

/** Changes asked for with an API key (an AI agent, a script), waiting for you, newest first. */
export const listApprovalsFn = createServerFn({ method: "GET" }).handler(async () =>
	apiRequest<Approval[]>("/approvals"),
);

/** How many are waiting, for the sidebar badge. Never fails the page: 0 when it can't be read. */
export const approvalCountFn = createServerFn({ method: "GET" }).handler(async () => {
	const res = await apiRequest<{ count: number }>("/approvals/count");
	return res.ok ? res.data.count : 0;
});

/** Make the change, as you. If it no longer works, it keeps waiting and the reason comes back. */
export const approveFn = createServerFn({ method: "POST" })
	.validator(z.object({ id: z.uuid() }))
	.handler(async ({ data }) =>
		apiRequest<Approval>(`/approvals/${data.id}/approve`, { method: "POST" }),
	);

/** Drop it: nothing changes. */
export const rejectFn = createServerFn({ method: "POST" })
	.validator(z.object({ id: z.uuid() }))
	.handler(async ({ data }) =>
		apiRequest<Approval>(`/approvals/${data.id}/reject`, { method: "POST" }),
	);

/** Edit a waiting request for a new transaction: the API tries the new version as you, keeps it
 * with its new preview, and it still waits. Nothing is made until it is approved. */
export const reviseApprovalFn = createServerFn({ method: "POST" })
	.validator(z.object({ id: z.uuid(), body: createSchema }))
	.handler(async ({ data }) =>
		apiRequest<Approval>(`/approvals/${data.id}`, { method: "PATCH", body: data.body }),
	);
