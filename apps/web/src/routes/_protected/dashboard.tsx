import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import IconButton from "@mui/material/IconButton";
import Typography from "@mui/material/Typography";
import { createFileRoute } from "@tanstack/react-router";
import { useState } from "react";
import { z } from "zod";
import BudgetAlert from "#/components/BudgetAlert";
import BalanceTrendCard from "#/components/dashboard/BalanceTrendCard";
import BudgetGoalsCard from "#/components/dashboard/BudgetGoalsCard";
import CreditUsageCard from "#/components/dashboard/CreditUsageCard";
import LatestTransactionsCard from "#/components/dashboard/LatestTransactionsCard";
import MoneyFlowCard from "#/components/dashboard/MoneyFlowCard";
import MonthlyCard from "#/components/dashboard/MonthlyCard";
import NeedsWantsCard from "#/components/dashboard/NeedsWantsCard";
import PeriodPicker from "#/components/dashboard/PeriodPicker";
import SectionGrid, { type Section } from "#/components/dashboard/SectionGrid";
import SpendingCard from "#/components/dashboard/SpendingCard";
import SpendingTrendCard from "#/components/dashboard/SpendingTrendCard";
import SummaryCard from "#/components/dashboard/SummaryCard";
import UpcomingSoonCard from "#/components/dashboard/UpcomingSoonCard";
import PageHeader from "#/components/PageHeader";
import PageSkeleton from "#/components/PageSkeleton";
import PendingOverlay from "#/components/PendingOverlay";
import IconSymbol from "#/components/Symbol";
import { creditUsage } from "#/lib/accounts";
import { CardMorph } from "#/lib/card-morph";
import { useHiddenSections, useSectionOrder } from "#/lib/dashboard-layout";
import { DEFAULT_SECTION_ORDER, orderSections } from "#/lib/dashboard";
import { formatDate, sumDecimals } from "#/lib/format";
import { isUsableRange, spanBefore, spanLabel } from "#/lib/period";
import { localToday } from "#/lib/planned";
import { unwrap } from "#/lib/unwrap";
import { defined } from "#/lib/utils";
import { listAccountsFn } from "#/server/accounts";
import { getMeFn } from "#/server/auth";
import { getBudgetFn } from "#/server/budget";
import { listGoalsFn } from "#/server/goals";
import { getAvailableToSpendFn, getBalanceTrendFn, getMonthlyStatsFn } from "#/server/stats";
import {
	getCategoryMonthsFn,
	getCategoryTotalsFn,
	getTransactionTotalsFn,
	listTransactionsFn,
	listUpcomingWithinSetting,
} from "#/server/transactions";

const searchSchema = z.object({
	// Any day in the budget period to show; leave it out for the current one.
	on: z.iso.date().optional().catch(undefined),
	// A custom range of dates instead of a period: both or neither.
	from: z.iso.date().optional().catch(undefined),
	to: z.iso.date().optional().catch(undefined),
});

const today = () => {
	const d = new Date();
	return new Date(d.getTime() - d.getTimezoneOffset() * 60_000).toISOString().slice(0, 10);
};

export const Route = createFileRoute("/_protected/dashboard")({
	// Slow loads show the page's shape; quick ones never flash it.
	pendingComponent: PageSkeleton,
	pendingMs: 500,
	pendingMinMs: 300,
	validateSearch: searchSchema,
	loaderDeps: ({ search }) => search,
	loader: async ({ deps }) => {
		const now = today();
		const range =
			deps.from && deps.to && isUsableRange({ date_from: deps.from, date_to: deps.to })
				? { date_from: deps.from, date_to: deps.to }
				: null;
		// These need no dates, so they start before the periods are known.
		const undated = Promise.all([
			listTransactionsFn({ data: { page: 1, pageSize: 10 } }),
			getBudgetFn({ data: {} }),
			listGoalsFn({ data: {} }),
			listAccountsFn(),
			getAvailableToSpendFn(),
			listUpcomingWithinSetting(getMeFn()),
		]);
		// The API knows where the budget periods fall, so the months come before what uses them.
		const monthly = unwrap(
			await getMonthlyStatsFn({
				data: { months: 12, to: range?.date_to ?? deps.on ?? now, periods: true },
			}),
		);
		const first = defined(monthly.months[0], "the first period");
		const previous = defined(monthly.months.at(-2), "the period before");
		const last = defined(monthly.months.at(-1), "this period");
		const shown = range ?? { date_from: last.date_from, date_to: last.date_to };
		const compared = range
			? spanBefore(range)
			: { date_from: previous.date_from, date_to: previous.date_to };
		// A period that has not ended yet is shown up to today, so the line doesn't run flat.
		const trendEnd = shown.date_to > now && shown.date_from <= now ? now : shown.date_to;

		const [totals, before, categories, trend, categoryMonths] = await Promise.all([
			getTransactionTotalsFn({ data: shown }),
			getTransactionTotalsFn({ data: compared }),
			getCategoryTotalsFn({ data: shown }),
			getBalanceTrendFn({ data: { from: shown.date_from, to: trendEnd } }),
			// a year of spending by category, for the "Spending by month" card (works without it)
			getCategoryMonthsFn({
				data: { date_from: first.date_from, date_to: last.date_to, periods: true },
			}),
		]);
		const [latest, budget, goals, accounts, available, upcoming] = await undated;
		return {
			shown,
			compared,
			custom: range !== null,
			totals: unwrap(totals),
			before: unwrap(before),
			categories: unwrap(categories),
			monthly,
			trend: unwrap(trend),
			latest: unwrap(latest).items.slice(0, 5),
			// planned bills and income, soonest first (the page works without them)
			upcoming: upcoming.ok ? upcoming.data : [],
			asOf: localToday(),
			categoryMonths: categoryMonths.ok ? categoryMonths.data : null,
			// the page works without these two
			available: available.ok ? available.data : null,
			budget: budget.ok ? budget.data : null,
			goals: goals.ok ? goals.data : [],
			// cards and overdrafts with a credit limit (the page works without them)
			creditAccounts: accounts.ok
				? accounts.data.filter((a) => !a.exclude_from_stats && creditUsage(a))
				: [],
		};
	},
	component: DashboardPage,
});

function DashboardPage() {
	const {
		shown: span,
		compared,
		custom,
		totals,
		before,
		categories,
		monthly,
		trend,
		latest,
		budget,
		goals,
		creditAccounts,
		available,
		upcoming,
		asOf,
		categoryMonths,
	} = Route.useLoaderData();
	const [editing, setEditing] = useState(false);
	// the order being arranged (null is the default one); saved once, when the user is done
	const [savedOrder, saveOrder] = useSectionOrder();
	const [draft, setDraft] = useState<string[] | null>(null);
	// sections turned off on this device; the draft is saved on Done
	const [hidden, saveHidden] = useHiddenSections();
	const [draftHidden, setDraftHidden] = useState<ReadonlySet<string>>(new Set());
	const navigate = Route.useNavigate();
	const goTo = (on: string | undefined) => navigate({ search: { on }, replace: true });
	const label = spanLabel(span, custom);
	const previousLabel = spanLabel(compared, custom);
	const isCurrent = !custom && span.date_from <= asOf && asOf <= span.date_to;

	const saved = sumDecimals([totals.income, `-${totals.expense}`]);

	const sections: Section[] = [
		{
			// the id of the old "Income, spent and saved" section, so a saved order keeps its place
			id: "metrics",
			label: "Summary",
			span: 6,
			node: (
				<SummaryCard
					available={available}
					kept={saved}
					totals={totals}
					before={before}
					months={monthly.months}
					previousLabel={previousLabel}
				/>
			),
		},
		{
			id: "spending",
			label: "Spending by category",
			span: 2,
			node: <SpendingCard categories={categories} period={label} />,
		},
		{
			id: "balance",
			label: "Net worth",
			span: 4,
			node: <BalanceTrendCard trend={trend} against={formatDate(span.date_from)} />,
		},
		{
			id: "monthly",
			label: "Cash flow",
			span: 4,
			node: <MonthlyCard stats={monthly} />,
		},
		{
			id: "budget",
			label: "Budget and goals",
			span: 2,
			node: <BudgetGoalsCard budget={budget} goals={goals} />,
		},
		// only once there is some spending in the year to stack
		...(categoryMonths?.categories.some((c) => c.type === "expense" && Number(c.total) > 0)
			? [
					{
						id: "spending-trend",
						label: "Spending by month",
						span: 6,
						node: <SpendingTrendCard data={categoryMonths} periods={monthly.months} />,
					},
				]
			: []),
		{
			id: "needs-wants",
			label: "Needs and wants",
			span: 6,
			node: <NeedsWantsCard categories={categories} period={label} />,
		},
		{
			id: "money-flow",
			label: "Money flow",
			span: 6,
			node: <MoneyFlowCard categories={categories} period={label} />,
		},
		...(creditAccounts.length > 0
			? [
					{
						id: "credit",
						label: "Credit used",
						span: 6,
						node: <CreditUsageCard accounts={creditAccounts} />,
					},
				]
			: []),
		{
			id: "upcoming",
			label: "Coming up",
			span: 3,
			node: <UpcomingSoonCard upcoming={upcoming} today={asOf} />,
		},
		{
			id: "latest",
			label: "Latest transactions",
			span: 3,
			node: <LatestTransactionsCard transactions={latest} />,
		},
	];
	const byId = new Map(sections.map((section) => [section.id, section]));
	const ordered = orderSections(
		(editing ? draft : savedOrder.length > 0 ? savedOrder : null) ?? DEFAULT_SECTION_ORDER,
		sections.map((section) => section.id),
	).flatMap((id) => byId.get(id) ?? []);

	const shown = editing ? ordered : ordered.filter((section) => !hidden.has(section.id));

	function toggleHidden(id: string) {
		const next = new Set(draftHidden);
		if (!next.delete(id)) next.add(id);
		setDraftHidden(next);
	}

	function startEditing() {
		setDraft(ordered.map((section) => section.id));
		setDraftHidden(hidden);
		setEditing(true);
	}

	function finishEditing() {
		saveOrder(draft ?? []);
		saveHidden(draftHidden);
		setEditing(false);
	}

	return (
		<CardMorph direction="up">
			<PageHeader
				title="Dashboard"
				symbol="grid_view"
				accent="blue"
				shape={4}
				description="Your money this period: what came in, what went out, and what is left to spend."
				action={
					<PeriodPicker
						span={span}
						custom={custom}
						isCurrent={isCurrent}
						onPeriod={goTo}
						onRange={({ date_from, date_to }) =>
							navigate({ search: { from: date_from, to: date_to }, replace: true })
						}
					>
						<IconButton
							color="inherit"
							size="small"
							aria-label="Arrange the dashboard"
							aria-pressed={editing}
							disabled={editing}
							onClick={startEditing}
						>
							<IconSymbol name="tune" size={22} />
						</IconButton>
					</PeriodPicker>
				}
			/>

			<BudgetAlert budget={budget} />

			{editing && (
				<Box
					sx={{
						display: "flex",
						alignItems: "center",
						justifyContent: "space-between",
						gap: 1,
						flexWrap: "wrap",
						mb: 2,
					}}
				>
					<Typography variant="body2" color="text.secondary">
						Drag the cards by their handle, or use the arrows, to put them in the order you like.
						The eye turns a card off. Both are kept on this device.
					</Typography>
					<Box sx={{ display: "flex", gap: 1 }}>
						<Button
							color="inherit"
							size="small"
							onClick={() => {
								setDraft(null);
								setDraftHidden(new Set());
							}}
						>
							Reset
						</Button>
						<Button variant="contained" size="small" onClick={finishEditing}>
							Done
						</Button>
					</Box>
				</Box>
			)}

			<PendingOverlay>
				{shown.length === 0 ? (
					<Typography color="text.secondary">
						Every card is turned off. Use the tune button to bring some back.
					</Typography>
				) : (
					<SectionGrid
						sections={shown}
						editing={editing}
						hidden={draftHidden}
						onReorder={setDraft}
						onToggleHidden={toggleHidden}
					/>
				)}
			</PendingOverlay>
		</CardMorph>
	);
}
