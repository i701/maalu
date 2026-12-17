import { createFileRoute, notFound, redirect } from "@tanstack/react-router";
import { useRef, useState } from "react";
import { z } from "zod";
import AccountActions from "#/components/account/AccountActions";
import AccountBankLedger from "#/components/account/AccountBankLedger";
import AccountBalanceChart from "#/components/account/AccountBalanceChart";
import AccountCards from "#/components/account/AccountCards";
import CardStatementPanel from "#/components/account/CardStatementPanel";
import AccountPlanned from "#/components/account/AccountPlanned";
import AccountSummary from "#/components/account/AccountSummary";
import AccountTransactionList from "#/components/account/AccountTransactionList";
import EmptyState from "#/components/EmptyState";
import { useNotify } from "#/components/Notify";
import PageHeader from "#/components/PageHeader";
import { RouterLink } from "#/components/RouterLinks";
import { DEFAULT_HISTORY_RANGE, accountDock, balanceMap } from "#/lib/account-detail";
import { accountIdentity } from "#/lib/accounts";
import { repaymentSeed } from "#/lib/cards";
import { formatAgo, sumDecimals } from "#/lib/format";
import { spanLabel } from "#/lib/period";
import { lastPageIfOutOfRange, PAGE_SIZES, pageSearch } from "#/lib/pagination";
import { localToday } from "#/lib/planned";
import { unwrap } from "#/lib/unwrap";
import {
	getAccountFn,
	getBalanceHistoryFn,
	getBalancesAfterFn,
	listAccountsFn,
	listCardStatementsFn,
} from "#/server/accounts";
import { getBankSummaryFn, listBankConnectionsFn, listBankRowsFn } from "#/server/bank-connections";
import { listCategoriesFn } from "#/server/categories";
import { listCurrenciesFn } from "#/server/currencies";
import { listSubscriptionsFn } from "#/server/subscriptions";
import { listCardsFn } from "#/server/cards";
import { listTagsFn } from "#/server/tags";
import { listTemplatesFn } from "#/server/templates";
import { findPeriods } from "#/server/periods";
import {
	getTransactionFn,
	getTransactionTotalsFn,
	listTransactionsFn,
	listUpcomingFn,
} from "#/server/transactions";
import { listVendorsFn } from "#/server/vendors";
import {
	ACCOUNT_GROUP_LABELS,
	BANK_LEDGER_SHOWS,
	TRANSACTION_TYPES,
	type Account,
	type BankConnection,
	type BankLedgerRow,
	type BankLedgerSummary,
	type Card,
	type Transaction,
} from "#/types/api";

// the bank's rows come ten to a page by default: a glance, not a statement
const BANK_PAGE_SIZE = 10;

const searchSchema = z.object({
	...pageSearch,
	// coerce: the router parses a typed ?q=2026 as a number, which should still be a search
	q: z.coerce.string().max(100).optional().catch(undefined),
	type: z.enum(TRANSACTION_TYPES).optional().catch(undefined),
	date_from: z.iso.date().optional().catch(undefined),
	date_to: z.iso.date().optional().catch(undefined),
	// the bank's rows (From BML): which ones, and their own page
	bankShow: z.enum(BANK_LEDGER_SHOWS).optional().catch(undefined),
	bankPage: z.number().int().min(1).optional().catch(undefined),
	bankPageSize: z
		.number()
		.int()
		.refine((v) => PAGE_SIZES.includes(v))
		.optional()
		.catch(undefined),
	// how far back the balance chart goes
	days: z
		.union([z.literal(30), z.literal(90), z.literal(365)])
		.optional()
		.catch(undefined),
});

/** What came into and went out of the account in the current budget period, and the period's
 * name. Null when either cannot be had: the page shows the rest. */
async function loadPeriodTotals(accountId: string, today: string) {
	const period = (await findPeriods(today))?.current;
	if (!period) return null;
	const shown = { date_from: period.date_from, date_to: period.date_to };
	const totals = await getTransactionTotalsFn({ data: { account_id: accountId, ...shown } });
	return totals.ok ? { ...totals.data, label: spanLabel(shown) } : null;
}

export const Route = createFileRoute("/_protected/accounts/$id")({
	validateSearch: searchSchema,
	loaderDeps: ({ search }) => search,
	loader: async ({ params, deps }) => {
		if (!z.uuid().safeParse(params.id).success) throw notFound();
		const today = localToday();
		const [
			account,
			list,
			totals,
			upcoming,
			vendors,
			subscriptions,
			accounts,
			templates,
			tags,
			categories,
			currencies,
			cards,
			history,
			balancesAfter,
			statements,
			banks,
			bankSummary,
			bankRows,
		] = await Promise.all([
			getAccountFn({ data: { id: params.id } }),
			listTransactionsFn({ data: { ...deps, account_id: params.id } }),
			loadPeriodTotals(params.id, today),
			listUpcomingFn(),
			listVendorsFn(),
			listSubscriptionsFn(),
			listAccountsFn(),
			listTemplatesFn(),
			listTagsFn(),
			listCategoriesFn(),
			listCurrenciesFn(),
			listCardsFn(),
			getBalanceHistoryFn({ data: { id: params.id, days: deps.days ?? DEFAULT_HISTORY_RANGE } }),
			getBalancesAfterFn({ data: { id: params.id } }),
			listCardStatementsFn(),
			listBankConnectionsFn(),
			getBankSummaryFn({ data: { account_id: params.id } }),
			listBankRowsFn({
				data: {
					account_id: params.id,
					show: deps.bankShow,
					page: deps.bankPage ?? 1,
					pageSize: deps.bankPageSize ?? BANK_PAGE_SIZE,
				},
			}),
		]);
		if (!account.ok && account.status === 404) throw notFound();
		const rows = unwrap(list);
		const last = lastPageIfOutOfRange({
			page: deps.page,
			pageSize: deps.pageSize,
			total: rows.total,
			itemCount: rows.items.length,
		});
		// e.g. the last row of the last page was deleted: land on the last page that has rows
		if (last)
			throw redirect({
				to: "/accounts/$id",
				params: { id: params.id },
				search: { ...deps, page: last },
			});
		// the same for From BML: its last waiting row on its last page was left out, say
		const lastBank = bankRows.ok
			? lastPageIfOutOfRange({
					page: deps.bankPage ?? 1,
					pageSize: deps.bankPageSize ?? BANK_PAGE_SIZE,
					total: bankRows.total ?? 0,
					itemCount: bankRows.data.length,
				})
			: null;
		if (lastBank)
			throw redirect({
				to: "/accounts/$id",
				params: { id: params.id },
				search: { ...deps, bankPage: lastBank },
			});
		return {
			account: unwrap(account),
			...rows,
			history: unwrap(history),
			statement: (statements.ok ? statements.data : []).find((x) => x.account_id === params.id),
			balances: balanceMap(balancesAfter.ok ? balancesAfter.data : []),
			// the account's bank beside it (From BML); null when no bank account is this account
			ledger:
				bankSummary.ok && bankRows.ok
					? {
							summary: bankSummary.data,
							rows: bankRows.data,
							total: bankRows.total ?? bankRows.data.length,
						}
					: null,
			// the bank sign-in this account is linked through, for its last read and Read now
			bank:
				(banks.ok ? banks.data : []).find((c) =>
					c.accounts.some((a) => a.linked && a.account_id === params.id),
				) ?? null,
			totals,
			// planned ones that touch this account, soonest first (the API already orders them)
			planned: (upcoming.ok ? upcoming.data : []).filter(
				(t) => t.account?.id === params.id || t.to_account?.id === params.id,
			),
			today,
			lists: {
				vendors: unwrap(vendors),
				subscriptions: unwrap(subscriptions),
				accounts: unwrap(accounts),
				cards: unwrap(cards),
				templates: unwrap(templates),
				tags: unwrap(tags),
				categories: unwrap(categories),
				currencies,
			},
		};
	},
	notFoundComponent: () => (
		<EmptyState symbol="account_balance" accent="slate">
			There is no account with that address.{" "}
			<RouterLink to="/accounts">See your accounts</RouterLink>
		</EmptyState>
	),
	component: AccountPage,
});

/** The pills under the account's name: its group and currency, archived, and linked to a bank with
 * when the bank was last read (or that it must be connected again). */
function accountStats(account: Account, bank: BankConnection | null) {
	const stats = [
		{ symbol: "category", label: ACCOUNT_GROUP_LABELS[account.group] },
		{ symbol: "payments", label: account.currency },
	];
	if (account.archived_at !== null) stats.push({ symbol: "inventory_2", label: "Archived" });
	if (account.linked_bank) {
		const name = account.linked_bank.toUpperCase();
		const read = bank?.last_fetched_at ? `read ${formatAgo(bank.last_fetched_at)}` : "not read yet";
		const state = bank?.status === "reconnect" ? `connect ${name} again` : read;
		stats.push({ symbol: "account_balance", label: `Linked to ${name} · ${state}` });
	}
	return stats;
}

/** A row of From BML opened: its transaction, fetched for the list's edit form. Only the last
 * row clicked opens: an earlier click answered later must not swap the form's transaction under
 * the values it was filled with. */
function useOpenTransaction() {
	const [opened, setOpened] = useState<Transaction | null>(null);
	const latest = useRef(0);
	const notify = useNotify();
	async function open(id: string) {
		const asked = ++latest.current;
		const res = await getTransactionFn({ data: { id } });
		if (asked !== latest.current) return; // another row was clicked since, or the form closed
		if (res.ok) setOpened(res.data);
		else notify(res.error);
	}
	function close() {
		latest.current += 1;
		setOpened(null);
	}
	return { opened, open: (id: string) => void open(id), close };
}

/** From BML, with its filter and page kept in the URL; nothing when no bank reaches the account. */
function AccountLedger({
	ledger,
	currency,
	onOpen,
}: {
	ledger: { summary: BankLedgerSummary; rows: BankLedgerRow[]; total: number } | null;
	currency: string;
	onOpen: (transactionId: string) => void;
}) {
	const search = Route.useSearch();
	const navigate = Route.useNavigate();
	if (!ledger) return null;
	return (
		<AccountBankLedger
			summary={ledger.summary}
			rows={ledger.rows}
			total={ledger.total}
			currency={currency}
			show={search.bankShow}
			page={search.bankPage ?? 1}
			pageSize={search.bankPageSize ?? BANK_PAGE_SIZE}
			onShow={(bankShow) =>
				navigate({ search: (p) => ({ ...p, bankShow, bankPage: undefined }), replace: true })
			}
			onPage={(bankPage) => navigate({ search: (p) => ({ ...p, bankPage }), replace: true })}
			onPageSize={(bankPageSize) =>
				navigate({ search: (p) => ({ ...p, bankPageSize, bankPage: undefined }) })
			}
			onOpen={onOpen}
		/>
	);
}

function AccountPage() {
	const {
		account,
		items,
		total,
		totals,
		planned,
		today,
		lists,
		history,
		balances,
		statement,
		bank,
		ledger,
	} = Route.useLoaderData();
	const { user } = Route.useRouteContext();
	const search = Route.useSearch();
	const navigate = Route.useNavigate();
	const [adding, setAdding] = useState(false);
	const opening = useOpenTransaction();
	const [repaying, setRepaying] = useState<Card | null>(null);
	// the credit card on this account that has somewhere to be repaid from
	const repayCard = lists.cards.find(
		(c) => c.kind === "credit" && c.account.id === account.id && c.repay_account,
	);
	// a repayment starts at what is still to pay on the statement
	const repayAmount =
		statement && Number(statement.remaining) > 0 ? sumDecimals([statement.remaining]) : "";
	const identity = accountIdentity(account);

	return (
		<>
			<PageHeader
				title={account.name}
				symbol="account_balance"
				accent="green"
				shape={1}
				stats={accountStats(account, bank)}
				description={[identity, account.description].filter(Boolean).join(" · ") || "An account"}
				dock={accountDock(account, totals)}
				action={
					<AccountActions
						account={account}
						accounts={lists.accounts}
						currencies={lists.currencies}
						baseCurrency={user.base_currency}
						bank={bank}
						onAdd={() => {
							opening.close(); // a From BML row still loading must not take this form over
							setAdding(true);
						}}
					/>
				}
			/>
			<AccountSummary account={account} totals={totals} baseCurrency={user.base_currency} />
			{statement && (
				<CardStatementPanel
					statement={statement}
					onRepay={
						repayCard
							? () => {
									opening.close();
									setRepaying(repayCard);
								}
							: undefined
					}
				/>
			)}
			<AccountBalanceChart
				history={history}
				days={search.days ?? DEFAULT_HISTORY_RANGE}
				onDays={(days) => navigate({ search: (p) => ({ ...p, days }), replace: true })}
			/>
			<AccountLedger ledger={ledger} currency={account.currency} onOpen={opening.open} />
			<AccountPlanned items={planned} accountId={account.id} today={today} />
			<AccountCards
				account={account}
				accounts={lists.accounts}
				cards={lists.cards}
				onRepay={setRepaying}
			/>
			<AccountTransactionList
				account={account}
				items={items}
				total={total}
				page={search.page}
				pageSize={search.pageSize}
				filters={search}
				lists={{ ...lists, baseCurrency: user.base_currency }}
				balances={balances}
				adding={adding || repaying !== null}
				seed={repaying ? (repaymentSeed(repaying, repayAmount) ?? undefined) : undefined}
				onAddingDone={() => {
					setAdding(false);
					setRepaying(null);
				}}
				opened={opening.opened}
				onOpenedDone={opening.close}
				onFilters={(change) => navigate({ search: (p) => ({ ...p, ...change, page: 1 }) })}
				onPage={(page) => navigate({ search: (p) => ({ ...p, page }), replace: true })}
				onPageSize={(pageSize) => navigate({ search: (p) => ({ ...p, pageSize, page: 1 }) })}
			/>
		</>
	);
}
