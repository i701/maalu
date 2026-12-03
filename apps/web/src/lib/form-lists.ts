import type { FormLists } from "#/components/account/AccountTransactionList";
import { listAccountsFn } from "#/server/accounts";
import { listCardsFn } from "#/server/cards";
import { listCategoriesFn } from "#/server/categories";
import { listCurrenciesFn } from "#/server/currencies";
import { listSubscriptionsFn } from "#/server/subscriptions";
import { listTagsFn } from "#/server/tags";
import { listVendorsFn } from "#/server/vendors";
import type { ApiResult } from "#/types/api";

const rows = <T>(result: ApiResult<T[]>): T[] => (result.ok ? result.data : []);

/** What the transaction form needs, fetched when it is opened from a page that has no other use
 * for it (Pending, to edit a request). Templates are left out: an edited request is not started
 * from one. A list that can't be read is empty, as the form still works without it, except the
 * accounts and cards: the form finds the request's account and card in them, and without them
 * would refuse a transfer's accounts or save no card. */
export async function loadFormLists(baseCurrency: string): Promise<ApiResult<FormLists>> {
	const [tags, vendors, categories, subscriptions, accounts, cards, currencies] = await Promise.all(
		[
			listTagsFn(),
			listVendorsFn(),
			listCategoriesFn(),
			listSubscriptionsFn(),
			listAccountsFn(),
			listCardsFn(),
			listCurrenciesFn(),
		],
	);
	if (!accounts.ok) return accounts;
	if (!cards.ok) return cards;
	return {
		ok: true,
		data: {
			templates: [],
			tags: rows(tags),
			vendors: rows(vendors),
			categories: rows(categories),
			subscriptions: rows(subscriptions),
			accounts: accounts.data,
			cards: cards.data,
			currencies,
			baseCurrency,
		},
	};
}
