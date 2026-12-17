import { createServerFn } from "@tanstack/react-start";
import { z } from "zod";
import type { PageResult } from "#/lib/pagination";
import { DEFAULT_PAGE_SIZE, PAGE_SIZES } from "#/lib/pagination";
import { UPCOMING_DAYS_DEFAULT, UPCOMING_DAYS_MAX, UPCOMING_DAYS_MIN } from "#/lib/dashboard";
import { MAX_SELECT_ALL } from "#/lib/selection";
import {
	type ApiResult,
	type BulkResult,
	type CategoryMonths,
	type CategoryTotals,
	PAYMENT_METHODS,
	type PlaceTotals,
	TRANSACTION_TYPES,
	type Transaction,
	type TransactionTotals,
	type TransferSuggestion,
	type User,
} from "#/types/api";
import { apiRequest } from "./api";

function formatLocalDate(date: Date): string {
	const year = date.getFullYear();
	const month = String(date.getMonth() + 1).padStart(2, "0");
	const day = String(date.getDate()).padStart(2, "0");
	return `${year}-${month}-${day}`;
}

// Decimals are validated as strings and forwarded untouched: no float round-trip. Amounts are
// always positive: the transaction `type` decides whether money comes in or goes out.
const amount = z
	.string()
	.trim()
	.regex(/^\d+(\.\d{1,4})?$/, "Enter a valid positive amount (max 4 decimals)")
	.refine((v) => Number(v) > 0, "Amount must be greater than 0");
const exchangeRate = z
	.string()
	.trim()
	.regex(/^\d+(\.\d{1,8})?$/, "Enter a valid rate (max 8 decimals)")
	.refine((v) => Number(v) > 0, "Rate must be greater than 0");
// "14:30" from a time input, or "14:30:00" as the API sends it.
const timeOfDay = z.string().regex(/^\d{2}:\d{2}(:\d{2})?$/);
const currency = z.string().regex(/^[A-Za-z]{3}$/, "Use a 3-letter currency code");

/** The same rules for the forms that build these requests. */
export { amount as positiveAmount, exchangeRate, timeOfDay };

const splitSchema = z.object({
	name: z.string().trim().min(1).max(200),
	quantity: z
		.string()
		.regex(/^\d+(\.\d{1,3})?$/)
		.refine((v) => Number(v) > 0),
	category: z.string().trim().min(1).max(100),
	amount,
	tax_amount: z
		.string()
		.regex(/^\d+(\.\d{1,4})?$/)
		.nullable()
		.optional(),
	// On a refund's line: the item of the purchase it gives back.
	refund_of_split_id: z.uuid().optional(),
});

/** A coordinate as a decimal string with up to six decimals, within +-`limit` degrees. */
const coordinate = (limit: number) =>
	z
		.string()
		.regex(/^-?\d{1,3}(\.\d{1,6})?$/, "Enter a valid coordinate")
		.refine((v) => Math.abs(Number(v)) <= limit, `Must be within ${limit} degrees`);

/** What creating a transaction sends; also what editing a request an API key made sends. */
export const createSchema = z.object({
	type: z.enum(TRANSACTION_TYPES),
	amount,
	currency: currency.optional(),
	exchange_rate: exchangeRate.optional(),
	// Required for income/expense; transfers have neither (the API enforces this).
	payment_method: z.enum(PAYMENT_METHODS).optional(),
	category: z.string().trim().min(1).max(100).optional(),
	description: z.string().nullable().optional(),
	transaction_date: z.iso.date(),
	transaction_time: timeOfDay.nullable().optional(),
	splits: z.array(splitSchema).min(1).optional(),
	vendor_name: z.string().trim().min(1).max(200).optional(),
	subscription_id: z.uuid().optional(),
	// Income only: makes this a refund of that expense.
	refund_of_id: z.uuid().optional(),
	account_id: z.uuid().optional(),
	card_id: z.uuid().optional(),
	to_account_id: z.uuid().optional(),
	to_amount: amount.optional(),
	tags: z.array(z.string().trim().min(1).max(50)).max(10).optional(),
	planned: z.boolean().optional(),
	// where it happened: both coordinates or neither (null removes them when updating)
	latitude: coordinate(90).nullable().optional(),
	longitude: coordinate(180).nullable().optional(),
	place: z.string().trim().max(200).nullable().optional(),
});
export type TransactionCreateInput = z.input<typeof createSchema>;

const updateSchema = z.object({
	id: z.uuid(),
	changes: createSchema
		.omit({ vendor_name: true, refund_of_id: true })
		.partial()
		.extend({
			vendor_name: z.string().trim().min(1).max(200).optional(),
			vendor_id: z.null().optional(), // explicit null unlinks the vendor
			// A purchase's id makes this income a refund of it; null makes a refund plain income
			refund_of_id: z.uuid().nullable().optional(),
			subscription_id: z.uuid().nullable().optional(), // explicit null unlinks the subscription
			account_id: z.uuid().nullable().optional(), // explicit null unlinks the account
			card_id: z.uuid().nullable().optional(), // explicit null unlinks the card
			to_account_id: z.uuid().nullable().optional(),
			splits: z.array(splitSchema).min(1).nullable().optional(), // explicit null removes the split
		}),
});

const listSchema = z.object({
	page: z.number().int().min(1).default(1),
	pageSize: z
		.number()
		.int()
		.refine((v) => PAGE_SIZES.includes(v))
		.default(DEFAULT_PAGE_SIZE),
	type: z.enum(TRANSACTION_TYPES).optional(),
	payment_method: z.enum(PAYMENT_METHODS).optional(),
	vendor_id: z.uuid().optional(),
	category_id: z.uuid().optional(),
	tag_ids: z.array(z.uuid()).max(10).optional(),
	tag_match: z.enum(["any", "all"]).optional(),
	sorted_as: z.enum(["need", "want", "unsorted"]).optional(),
	account_id: z.uuid().optional(),
	card_id: z.uuid().optional(),
	currency: currency.optional(),
	q: z.string().max(100).optional(),
	// In the user's base currency, inclusive. Decimal strings, never floats.
	min_amount: z
		.string()
		.regex(/^\d+(\.\d{1,4})?$/)
		.optional(),
	max_amount: z
		.string()
		.regex(/^\d+(\.\d{1,4})?$/)
		.optional(),
	// Inclusive YYYY-MM-DD bounds on the transaction date.
	date_from: z.iso.date().optional(),
	date_to: z.iso.date().optional(),
});

/** The filters every transaction list endpoint shares, as the API's query parameters. */
const filterQuery = (data: Omit<z.infer<typeof listSchema>, "page" | "pageSize">) => ({
	type: data.type,
	payment_method: data.payment_method,
	vendor_id: data.vendor_id,
	category_id: data.category_id,
	tag_id: data.tag_ids,
	tag_match: data.tag_match,
	kind: data.sorted_as,
	account_id: data.account_id,
	card_id: data.card_id,
	currency: data.currency,
	q: data.q,
	min_amount: data.min_amount,
	max_amount: data.max_amount,
	date_from: data.date_from,
	date_to: data.date_to,
});

export const listTransactionsFn = createServerFn({ method: "GET" })
	.validator(listSchema)
	.handler(async ({ data }) => {
		const res = await apiRequest<Transaction[]>("/transactions", {
			query: {
				limit: data.pageSize,
				offset: (data.page - 1) * data.pageSize,
				...filterQuery(data),
			},
		});
		if (!res.ok) return res;
		// `total` is the number of matches across all pages (the API's X-Total-Count header).
		return {
			ok: true as const,
			data: {
				items: res.data,
				total: res.total ?? res.data.length,
			} satisfies PageResult<Transaction>,
		};
	});

/** Income / expense totals (base currency) for the same filters as the list. */
export const getTransactionTotalsFn = createServerFn({ method: "GET" })
	.validator(listSchema.omit({ page: true, pageSize: true }))
	.handler(async ({ data }) =>
		apiRequest<TransactionTotals>("/transactions/summary", {
			query: filterQuery(data),
		}),
	);

/** Income / expense per category (base currency) for the same filters as the list. */
export const getCategoryTotalsFn = createServerFn({ method: "GET" })
	.validator(listSchema.omit({ page: true, pageSize: true }))
	.handler(async ({ data }) =>
		apiRequest<CategoryTotals>("/transactions/categories", {
			query: filterQuery(data),
		}),
	);

/** Income and expense per category for each month in a range (the category-by-month table). */
export const getCategoryMonthsFn = createServerFn({ method: "GET" })
	.validator(
		z.object({
			date_from: z.iso.date().optional(),
			date_to: z.iso.date().optional(),
			account_id: z.uuid().optional(),
			periods: z.boolean().optional(),
		}),
	)
	.handler(async ({ data }) =>
		apiRequest<CategoryMonths>("/transactions/categories/monthly", {
			query: { ...data, periods: data.periods ? "true" : undefined },
		}),
	);

/** One live transaction by id (a 404 when it is not yours, or is in the trash). */
export const getTransactionFn = createServerFn({ method: "GET" })
	.validator(z.object({ id: z.uuid() }))
	.handler(async ({ data }) => apiRequest<Transaction>(`/transactions/${data.id}`));

export const createTransactionFn = createServerFn({ method: "POST" })
	.validator(createSchema)
	.handler(async ({ data }) =>
		apiRequest<Transaction>("/transactions", { method: "POST", body: data }),
	);

export const updateTransactionFn = createServerFn({ method: "POST" })
	.validator(updateSchema)
	.handler(async ({ data }) =>
		apiRequest<Transaction>(`/transactions/${data.id}`, {
			method: "PATCH",
			body: data.changes,
		}),
	);

/** Moves the transaction to the trash; it can be restored from there. */
export const deleteTransactionFn = createServerFn({ method: "POST" })
	.validator(z.object({ id: z.uuid() }))
	.handler(async ({ data }) => apiRequest<void>(`/transactions/${data.id}`, { method: "DELETE" }));

const bulkIds = z.object({ ids: z.array(z.uuid()).min(1).max(MAX_SELECT_ALL) });

/** The API takes this many ids per bulk request, so a bigger selection goes in several. */
const BULK_CHUNK = 500;

/** One bulk action over any number of ids (up to what "select all" allows), reported as one result.
 * Each batch is saved as it goes, so if one fails the earlier ones stay done. */
async function bulkCall(
	path: string,
	method: "POST" | "PATCH",
	ids: string[],
	rest: Record<string, unknown> = {},
): Promise<ApiResult<BulkResult>> {
	const total: BulkResult = { updated: 0, skipped: [] };
	for (let i = 0; i < ids.length; i += BULK_CHUNK) {
		const res = await apiRequest<BulkResult>(path, {
			method,
			body: { ...rest, ids: ids.slice(i, i + BULK_CHUNK) },
		});
		if (!res.ok) return res;
		total.updated += res.data.updated;
		total.skipped.push(...res.data.skipped);
	}
	return { ok: true, data: total };
}

/** Move many transactions to the trash. */
export const bulkTrashFn = createServerFn({ method: "POST" })
	.validator(bulkIds)
	.handler(async ({ data }) => bulkCall("/transactions/bulk/trash", "POST", data.ids));

export const bulkRestoreFn = createServerFn({ method: "POST" })
	.validator(bulkIds)
	.handler(async ({ data }) => bulkCall("/transactions/bulk/restore", "POST", data.ids));

/** Delete many for good: only ones already in the trash. */
export const bulkPurgeFn = createServerFn({ method: "POST" })
	.validator(bulkIds)
	.handler(async ({ data }) => bulkCall("/transactions/bulk/purge", "POST", data.ids));

/** Change the same things on many transactions; only the fields sent change. */
export const bulkUpdateFn = createServerFn({ method: "POST" })
	.validator(
		bulkIds.extend({
			category: z.string().trim().min(1).max(100).optional(),
			vendor_name: z.string().trim().min(1).max(200).optional(),
			payment_method: z.enum(PAYMENT_METHODS).optional(),
			add_tags: z.array(z.string().trim().min(1).max(50)).max(10).optional(),
			remove_tags: z.array(z.string().trim().min(1).max(50)).max(10).optional(),
		}),
	)
	.handler(async ({ data: { ids, ...rest } }) =>
		bulkCall("/transactions/bulk", "PATCH", ids, rest),
	);

/** The ids of every transaction the filters match, across all pages, for "select all". */
export const listMatchingIdsFn = createServerFn({ method: "GET" })
	.validator(listSchema.omit({ page: true, pageSize: true }))
	.handler(async ({ data }) =>
		apiRequest<string[]>("/transactions/ids", { query: filterQuery(data) }),
	);

/** The ids of everything in the trash, for "select all". */
export const listTrashIdsFn = createServerFn({ method: "GET" }).handler(async () =>
	apiRequest<string[]>("/transactions/trash/ids"),
);

/** The planned (upcoming) transactions, soonest first. With `days`, only those due within that many
 * days from today; overdue ones still lead. Without it, whatever their date. */
export const listUpcomingFn = createServerFn({ method: "GET" })
	.validator(
		z.object({ days: z.number().int().min(UPCOMING_DAYS_MIN).max(UPCOMING_DAYS_MAX) }).optional(),
	)
	.handler(async ({ data }) => {
		const query: Record<string, string | number> = { planned: "true", limit: 100 };
		if (data) {
			const end = new Date();
			end.setDate(end.getDate() + data.days);
			query.date_to = formatLocalDate(end);
		}
		return apiRequest<Transaction[]>("/transactions", { query });
	});

/** The upcoming transactions within the person's own "upcoming days" setting, from a `getMeFn()`
 * already in flight, so the page's one `/users/me` request is shared and nothing waits for it. */
export function listUpcomingWithinSetting(me: Promise<ApiResult<User>>) {
	return me.then((result) =>
		listUpcomingFn({
			data: { days: result.ok ? result.data.upcoming_days : UPCOMING_DAYS_DEFAULT },
		}),
	);
}

/** Mark a planned transaction as paid, optionally with the real date and amount. */
export const postTransactionFn = createServerFn({ method: "POST" })
	.validator(
		z.object({
			id: z.uuid(),
			transaction_date: z.iso.date().optional(),
			// null clears the planned time; leaving it out keeps it
			transaction_time: timeOfDay.nullable().optional(),
			amount: amount.optional(),
			// a bill in another currency: the real rate, or what it really cost in the base currency
			exchange_rate: exchangeRate.optional(),
			base_amount: amount.optional(),
		}),
	)
	.handler(async ({ data }) =>
		apiRequest<Transaction>(`/transactions/${data.id}/post`, {
			method: "POST",
			body: {
				transaction_date: data.transaction_date,
				transaction_time: data.transaction_time,
				amount: data.amount,
				exchange_rate: data.exchange_rate,
				base_amount: data.base_amount,
			},
		}),
	);

export const listTrashFn = createServerFn({ method: "GET" })
	.validator(
		z.object({
			page: z.number().int().min(1),
			pageSize: z.number().int().min(1),
		}),
	)
	.handler(async ({ data }) => {
		const res = await apiRequest<Transaction[]>("/transactions/trash", {
			query: { limit: data.pageSize, offset: (data.page - 1) * data.pageSize },
		});
		if (!res.ok) return res;
		return {
			ok: true as const,
			data: {
				items: res.data,
				total: res.total ?? res.data.length,
			} satisfies PageResult<Transaction>,
		};
	});

export const restoreTransactionFn = createServerFn({ method: "POST" })
	.validator(z.object({ id: z.uuid() }))
	.handler(async ({ data }) =>
		apiRequest<Transaction>(`/transactions/${data.id}/restore`, {
			method: "POST",
		}),
	);

/** Deletes for good: only a transaction already in the trash. */
export const deleteTransactionPermanentlyFn = createServerFn({ method: "POST" })
	.validator(z.object({ id: z.uuid() }))
	.handler(async ({ data }) =>
		apiRequest<void>(`/transactions/${data.id}/permanent`, {
			method: "DELETE",
		}),
	);

/** Purchases an income could be linked to as a refund, most likely first. */
export const listRefundCandidatesFn = createServerFn({ method: "GET" })
	.validator(z.object({ id: z.uuid(), q: z.string().max(100).optional() }))
	.handler(async ({ data }) =>
		apiRequest<Transaction[]>(`/transactions/${data.id}/refund-candidates`, {
			query: { q: data.q || undefined, limit: 20 },
		}),
	);

/** Pairs that look like one move of your own money entered twice (an expense and an income). */
export const listTransferSuggestionsFn = createServerFn({
	method: "GET",
}).handler(async () => apiRequest<TransferSuggestion[]>("/transactions/transfer-suggestions"));

const pairSchema = z.object({ expense_id: z.uuid(), income_id: z.uuid() });

/** Say a suggested pair is not a transfer, so it is not suggested again. */
export const dismissTransferSuggestionFn = createServerFn({ method: "POST" })
	.validator(pairSchema)
	.handler(async ({ data }) =>
		apiRequest<void>("/transactions/transfer-suggestions/dismiss", {
			method: "POST",
			body: data,
		}),
	);

/** Make an expense and an income, the two sides of one transfer, into that transfer. */
export const linkTransferFn = createServerFn({ method: "POST" })
	.validator(pairSchema)
	.handler(async ({ data }) =>
		apiRequest<Transaction>("/transactions/link-transfer", {
			method: "POST",
			body: data,
		}),
	);

/** Where the spending went, for the map: marked expenses grouped by spot. */
export const getPlacesFn = createServerFn({ method: "GET" })
	.validator(
		z.object({
			date_from: z.iso.date().optional(),
			date_to: z.iso.date().optional(),
		}),
	)
	.handler(async ({ data }) =>
		apiRequest<PlaceTotals>("/transactions/places", {
			query: { date_from: data.date_from, date_to: data.date_to },
		}),
	);
