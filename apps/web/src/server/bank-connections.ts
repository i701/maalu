import { createServerFn } from "@tanstack/react-start";
import { z } from "zod";
import type { BankConnection, ImportPreview } from "#/types/api";
import { apiRequest } from "./api";

/** What connecting BML takes: the device id and refresh token `just bml-link` prints. */
export const bmlConnectionSchema = z.object({
	device_id: z.string().trim().min(1, "Paste the device id").max(100),
	refresh_token: z.string().trim().min(1, "Paste the refresh token").max(4000),
});

/** Your bank connections and the accounts each reaches, matched to yours by number. */
export const listBankConnectionsFn = createServerFn({ method: "GET" }).handler(async () =>
	apiRequest<BankConnection[]>("/bank-connections"),
);

/** Connect BML. The API tries the token at once and keeps the one BML gives back. */
export const connectBmlFn = createServerFn({ method: "POST" })
	.validator(bmlConnectionSchema)
	.handler(async ({ data }) =>
		apiRequest<BankConnection>("/bank-connections", {
			method: "POST",
			body: { bank: "bml", ...data },
		}),
	);

/** Forget a connection and its stored sign-in. What was imported stays. */
export const removeBankConnectionFn = createServerFn({ method: "POST" })
	.validator(z.object({ id: z.uuid() }))
	.handler(async ({ data }) =>
		apiRequest<void>(`/bank-connections/${data.id}`, { method: "DELETE" }),
	);

/** Ask the bank again which accounts a connection reaches, when it could not say while connecting. */
export const listBankAccountsAgainFn = createServerFn({ method: "POST" })
	.validator(z.object({ id: z.uuid() }))
	.handler(async ({ data }) =>
		apiRequest<BankConnection>(`/bank-connections/${data.id}/accounts`, { method: "POST" }),
	);

/** An account's new rows from the bank, as an import preview (nothing is saved). */
export const fetchBankRowsFn = createServerFn({ method: "POST" })
	.validator(z.object({ id: z.uuid(), account_id: z.uuid(), since: z.iso.date().optional() }))
	.handler(async ({ data }) =>
		apiRequest<ImportPreview>(`/bank-connections/${data.id}/preview`, {
			method: "POST",
			body: { account_id: data.account_id, since: data.since },
		}),
	);
