import Box from "@mui/material/Box";
import Money from "#/components/Money";
import { creditUsage } from "#/lib/accounts";
import { formatMoney } from "#/lib/format";
import type { Account, TransactionTotals } from "#/types/api";
import CreditUsage from "../CreditUsage";
import MetricCard from "../dashboard/MetricCard";

/** The figures at the top of an account's page: what it holds, and what came in and went out this
 * period (in your base currency, transfers left out). */
export default function AccountSummary({
	account,
	totals,
	baseCurrency,
}: {
	account: Account;
	/** The current period's, with its name; null shows the balance alone */
	totals: (TransactionTotals & { label: string }) | null;
	baseCurrency: string;
}) {
	const foreign = account.currency !== baseCurrency;
	return (
		<Box sx={{ mb: 2.5 }}>
			{/* On a phone these three figures live in the banner's dock; the tiles are for wider screens. */}
			<Box
				sx={{
					display: { xs: "none", sm: "grid" },
					gap: { xs: 1, sm: 2 },
					gridTemplateColumns: { xs: "minmax(0, 1fr)", sm: "repeat(3, minmax(0, 1fr))" },
				}}
			>
				<MetricCard
					label={creditUsage(account) ? "Owed" : "Balance"}
					value={formatMoney(account.balance, account.currency)}
				/>
				{totals && (
					<>
						<MetricCard
							label={`In ${totals.label}`}
							value={formatMoney(totals.income, totals.currency)}
						/>
						<MetricCard
							label={`Out in ${totals.label}`}
							value={formatMoney(totals.expense, totals.currency)}
						/>
					</>
				)}
			</Box>
			{foreign && (
				<Box sx={{ color: "text.secondary", fontSize: 13, mt: 1 }}>
					Worth about <Money amount={account.base_balance} currency={baseCurrency} /> at{" "}
					{Number(account.exchange_rate)}. In and out are in {baseCurrency}.
				</Box>
			)}
			<CreditUsage account={account} />
		</Box>
	);
}
