import { createServerFn } from "@tanstack/react-start";
import { z } from "zod";
import { bankRowFields } from "#/lib/banks";
import {
	BANK_LEDGER_SHOWS,
	type BankConnection,
	type BankLedgerRow,
	type BankLedgerSummary,
	type BankRow,
	type BmlSignInStart,
	type ImportPreview,
} from "#/types/api";
import { apiRequest } from "./api";

/** What connecting BML takes: the device id and refresh token `just bml-link` prints. */
export const bmlConnectionSchema = z.object({
	device_id: z.string().trim().min(1, "Paste the device id").max(100),
	refresh_token: z.string().trim().min(1, "Paste the refresh token").max(4000),
});

/** Start connecting BML through its own sign-in: a link to open in a browser signed in to BML
 * Internet Banking, and a sealed note to send back with the address it ends on (15 minutes). */
export const startBmlSignInFn = createServerFn({ method: "POST" }).handler(async () =>
	apiRequest<BmlSignInStart>("/bank-connections/bml/sign-in", { method: "POST" }),
);

/** What finishing BML's sign-in takes: the address it ended on (or just its code). */
export const bmlSignInSchema = z.object({
	address: z.string().trim().min(1, "Paste the address BML's sign-in ended on").max(4000),
});

/** Finish connecting BML: Maalu swaps the code in that address for tokens and connects. */
export const finishBmlSignInFn = createServerFn({ method: "POST" })
	.validator(bmlSignInSchema.extend({ link: z.string().min(1).max(2000) }))
	.handler(async ({ data }) =>
		apiRequest<BankConnection>("/bank-connections/bml/sign-in/finish", {
			method: "POST",
			body: { link: data.link, address: data.address },
		}),
	);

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

/** Read the bank into the ledger now (the worker does it every 3 hours). The API answers at once
 * and reads after the response; the read has ended when the connection's `last_fetched_at` (or
 * `last_error`, or `status`) changes. */
export const readBankFn = createServerFn({ method: "POST" })
	.validator(z.object({ id: z.uuid() }))
	.handler(async ({ data }) =>
		apiRequest<BankConnection>(`/bank-connections/${data.id}/read`, { method: "POST" }),
	);

/** How far back the ledger reads the bank (null: everything it keeps); an earlier day is read on
 * the next read. */
export const setReadFromFn = createServerFn({ method: "POST" })
	.validator(z.object({ id: z.uuid(), read_from: z.iso.date().nullable() }))
	.handler(async ({ data }) =>
		apiRequest<BankConnection>(`/bank-connections/${data.id}`, {
			method: "PATCH",
			body: { read_from: data.read_from },
		}),
	);

/** An account's rows read from the bank and waiting for review, as an import preview. Reads the
 * ledger, not the bank (nothing is saved). */
export const fetchBankRowsFn = createServerFn({ method: "POST" })
	.validator(z.object({ id: z.uuid(), account_id: z.uuid(), since: z.iso.date().optional() }))
	.handler(async ({ data }) =>
		apiRequest<ImportPreview>(`/bank-connections/${data.id}/preview`, {
			method: "POST",
			body: { account_id: data.account_id, since: data.since },
		}),
	);

/** What the bank sent for a transaction imported from it, as name and text in the bank's order:
 * null data when no bank row backs it (the drawer leaves it out), a failed result when it could
 * not be asked (the drawer says so, rather than look as if there were none). */
export const bankRowFn = createServerFn({ method: "GET" })
	.validator(z.object({ transaction_id: z.uuid() }))
	.handler(async ({ data }) => {
		const res = await apiRequest<BankRow | null>(
			`/bank-connections/transactions/${data.transaction_id}`,
		);
		if (!res.ok) return res;
		const row = res.data && { bank: res.data.bank, fields: bankRowFields(res.data.raw) };
		return { ok: true as const, data: row };
	});

/** Link a bank account to a Maalu account (null: the one with its number, or a new one made from
 * what the bank says): from `since` on (null: everything the bank has), its rows become the
 * account's transactions by themselves after each read; rows already read come in at once. */
export const linkBankAccountFn = createServerFn({ method: "POST" })
	.validator(
		z.object({
			id: z.uuid(),
			number: z.string().min(1).max(50),
			account_id: z.uuid().nullable(),
			since: z.iso.date().nullable(),
		}),
	)
	.handler(async ({ data }) =>
		apiRequest<BankConnection>(`/bank-connections/${data.id}/link`, {
			method: "POST",
			body: { number: data.number, account_id: data.account_id, since: data.since },
		}),
	);

/** End a bank account's link: what came in stays, new rows wait for review again. */
export const unlinkBankAccountFn = createServerFn({ method: "POST" })
	.validator(z.object({ id: z.uuid(), number: z.string().min(1).max(50) }))
	.handler(async ({ data }) =>
		apiRequest<BankConnection>(`/bank-connections/${data.id}/unlink`, {
			method: "POST",
			body: { number: data.number },
		}),
	);

/** End an account's link from the account itself, with or without a connection that reaches its
 * bank account (one removed, or a backup restored without its sign-ins). */
export const unlinkAccountFn = createServerFn({ method: "POST" })
	.validator(z.object({ account_id: z.uuid() }))
	.handler(async ({ data }) =>
		apiRequest<void>(`/bank-connections/accounts/${data.account_id}/unlink`, { method: "POST" }),
	);

/** Leave out a transaction that came from the bank (a linked account's can't be deleted): it goes
 * to the trash and its bank row is ignored, so it is not imported again. */
export const leaveOutFn = createServerFn({ method: "POST" })
	.validator(z.object({ id: z.uuid() }))
	.handler(async ({ data }) =>
		apiRequest<void>(`/bank-connections/transactions/${data.id}/leave-out`, { method: "POST" }),
	);

/** An account's bank beside Maalu: both balances and what of the bank's rows is not in Maalu yet.
 * A 404 when no bank account is this account. */
export const getBankSummaryFn = createServerFn({ method: "GET" })
	.validator(z.object({ account_id: z.uuid() }))
	.handler(async ({ data }) =>
		apiRequest<BankLedgerSummary>(`/bank-connections/accounts/${data.account_id}/summary`),
	);

/** A page of the rows the bank reported for an account, newest first (the ledger). */
export const listBankRowsFn = createServerFn({ method: "GET" })
	.validator(
		z.object({
			account_id: z.uuid(),
			show: z.enum(BANK_LEDGER_SHOWS).optional(),
			page: z.number().int().min(1),
			pageSize: z.number().int().min(1).max(200),
		}),
	)
	.handler(async ({ data }) =>
		apiRequest<BankLedgerRow[]>(`/bank-connections/accounts/${data.account_id}/rows`, {
			query: {
				show: data.show,
				limit: data.pageSize,
				offset: (data.page - 1) * data.pageSize,
			},
		}),
	);

/** Leave a waiting bank row out on purpose: it stops waiting and is never imported. */
export const leaveOutEntryFn = createServerFn({ method: "POST" })
	.validator(z.object({ id: z.uuid() }))
	.handler(async ({ data }) =>
		apiRequest<void>(`/bank-connections/entries/${data.id}/leave-out`, { method: "POST" }),
	);

/** Undo leaving a bank row out: its transaction comes back, or it waits for review again. */
export const bringBackEntryFn = createServerFn({ method: "POST" })
	.validator(z.object({ id: z.uuid() }))
	.handler(async ({ data }) =>
		apiRequest<void>(`/bank-connections/entries/${data.id}/bring-back`, { method: "POST" }),
	);
