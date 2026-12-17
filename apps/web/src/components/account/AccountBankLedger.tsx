import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import Link from "@mui/material/Link";
import TableCell from "@mui/material/TableCell";
import TableRow from "@mui/material/TableRow";
import Typography from "@mui/material/Typography";
import { useRouter } from "@tanstack/react-router";
import { memo } from "react";
import { bankGapText } from "#/lib/banks";
import { formatAgo, formatDate, formatMoney, formatTime } from "#/lib/format";
import { ACCENT } from "#/lib/m3";
import { useAction } from "#/lib/use-action";
import { bringBackEntryFn, leaveOutEntryFn } from "#/server/bank-connections";
import type { BankLedgerRow, BankLedgerShow, BankLedgerSummary } from "#/types/api";
import ChipFilter from "../ChipFilter";
import MobileCard from "../MobileCard";
import ResponsiveTable from "../ResponsiveTable";
import TableCard from "../TableCard";
import TablePager from "../TablePager";
import TonalChip from "../TonalChip";

/** What became of a bank row in Maalu. */
const STATUS = {
	matched: { label: "In Maalu", accent: ACCENT.green },
	new: { label: "Waiting", accent: ACCENT.amber },
	ignored: { label: "Left out", accent: ACCENT.slate },
} as const;

function RowChips({ row, bank }: { row: BankLedgerRow; bank: string }) {
	const status = STATUS[row.status];
	return (
		<Box sx={{ display: "flex", gap: 0.5, flexWrap: "wrap" }}>
			<TonalChip accent={status.accent} label={status.label} />
			{row.state === "today" && (
				<TonalChip accent={ACCENT.blue} label={`Not settled by ${bank} yet`} />
			)}
		</Box>
	);
}

/** Leave a waiting row out, or bring back one left out; nothing for one in Maalu. A refusal shows
 * under the button, and the rows are read again (another tab may have changed this one). */
function RowAction({ row }: { row: BankLedgerRow }) {
	const { run, pending, error } = useAction();
	const router = useRouter();
	if (row.status === "matched") return null;
	const waiting = row.status === "new";

	async function act() {
		const done = await run(() =>
			waiting
				? leaveOutEntryFn({ data: { id: row.id } })
				: bringBackEntryFn({ data: { id: row.id } }),
		);
		if (!done) await router.invalidate();
	}

	return (
		<Box>
			<Button
				size="small"
				color="inherit"
				loading={pending}
				onClick={() => void act()}
				sx={{ color: "text.secondary", whiteSpace: "nowrap" }}
			>
				{waiting ? "Leave out" : "Bring back"}
			</Button>
			{error && (
				<Typography variant="caption" sx={{ display: "block", color: "error.main" }}>
					{error}
				</Typography>
			)}
		</Box>
	);
}

/** A row in Maalu opens its transaction; a waiting or left-out one has none to open. */
function opens(row: BankLedgerRow): row is BankLedgerRow & { transaction_id: string } {
	return row.status === "matched" && row.transaction_id !== null;
}

function amountText(row: BankLedgerRow): string {
	return `${row.type === "income" ? "+" : "−"}${formatMoney(row.amount, row.currency)}`;
}

function whenText(row: BankLedgerRow): string {
	return [formatDate(row.happened_on), formatTime(row.happened_at)].filter(Boolean).join(", ");
}

/**
 * The account's bank beside it (the bank ledger): what the bank says it holds next to what
 * Maalu says, what explains a difference, and every row the bank reported with what became of it
 * in Maalu. Only for an account a bank sign-in reaches (linked, or with its number).
 */
const AccountBankLedger = memo(function AccountBankLedger({
	summary,
	rows,
	total,
	currency,
	show,
	page,
	pageSize,
	onShow,
	onPage,
	onPageSize,
	onOpen,
}: {
	summary: BankLedgerSummary;
	rows: BankLedgerRow[];
	total: number;
	currency: string;
	show: BankLedgerShow | undefined;
	page: number;
	pageSize: number;
	onShow: (show: BankLedgerShow | undefined) => void;
	onPage: (page: number) => void;
	onPageSize: (pageSize: number) => void;
	/** Open the transaction a row became in Maalu. */
	onOpen: (transactionId: string) => void;
}) {
	const bank = summary.bank.toUpperCase();
	const options = [
		{ value: "waiting" as const, label: `Waiting (${summary.waiting})` },
		{ value: "left_out" as const, label: `Left out (${summary.left_out})` },
		{ value: "not_settled" as const, label: `Not settled (${summary.not_settled})` },
	];
	return (
		<TableCard sx={{ mb: 2 }}>
			<Box sx={{ p: { xs: 2.5, sm: 3 }, pb: 1.5, display: "grid", gap: 1.5 }}>
				<Box sx={{ display: "flex", flexWrap: "wrap", alignItems: "baseline", gap: 1 }}>
					<Typography variant="h2" component="h2">
						From {bank}
					</Typography>
					<Typography variant="body2" sx={{ color: "text.secondary" }}>
						{summary.number} ·{" "}
						{summary.read_at ? `read ${formatAgo(summary.read_at)}` : "not read yet"}
					</Typography>
				</Box>
				<Box sx={{ display: "flex", flexWrap: "wrap", gap: { xs: 2, sm: 4 } }}>
					<Box>
						<Typography variant="caption" sx={{ color: "text.secondary" }}>
							{bank} says
						</Typography>
						<Typography sx={{ fontWeight: 600, fontVariantNumeric: "tabular-nums" }}>
							{summary.bank_balance === null ? "—" : formatMoney(summary.bank_balance, currency)}
						</Typography>
					</Box>
					<Box>
						<Typography variant="caption" sx={{ color: "text.secondary" }}>
							Maalu says
						</Typography>
						<Typography sx={{ fontWeight: 600, fontVariantNumeric: "tabular-nums" }}>
							{formatMoney(summary.maalu_balance, currency)}
						</Typography>
					</Box>
				</Box>
				<Typography variant="body2" sx={{ color: "text.secondary" }}>
					{bankGapText(summary, currency)}
				</Typography>
				<ChipFilter allLabel="All rows" value={show} options={options} onChange={onShow} />
			</Box>
			{rows.length === 0 ? (
				<Typography variant="body2" sx={{ color: "text.secondary", px: 3, pb: 3 }}>
					{show ? "No rows like that." : `Nothing read from ${bank} yet.`}
				</Typography>
			) : (
				<ResponsiveTable
					rows={rows}
					getKey={(row) => row.id}
					minWidth={720}
					head={
						<TableRow>
							<TableCell>When</TableCell>
							<TableCell>What</TableCell>
							<TableCell align="right">Amount</TableCell>
							<TableCell align="right">{bank} balance</TableCell>
							<TableCell>In Maalu</TableCell>
							<TableCell align="right" sx={{ width: 110 }} />
						</TableRow>
					}
					renderRow={(row) => (
						<TableRow
							hover
							onClick={opens(row) ? () => onOpen(row.transaction_id) : undefined}
							sx={opens(row) ? { cursor: "pointer" } : undefined}
						>
							<TableCell sx={{ whiteSpace: "nowrap", color: "text.secondary" }}>
								{whenText(row)}
							</TableCell>
							<TableCell>
								{opens(row) ? (
									// the keyboard's way in; a click anywhere on the row does the same
									<Link
										component="button"
										type="button"
										variant="body2"
										color="inherit"
										underline="hover"
										onClick={(e) => {
											e.stopPropagation();
											onOpen(row.transaction_id);
										}}
										sx={{ textAlign: "left", display: "block" }}
									>
										{row.description}
									</Link>
								) : (
									<Typography variant="body2">{row.description}</Typography>
								)}
								<Typography variant="caption" sx={{ color: "text.secondary" }}>
									{row.bank_kind}
								</Typography>
							</TableCell>
							<TableCell
								align="right"
								sx={{
									whiteSpace: "nowrap",
									fontVariantNumeric: "tabular-nums",
									color: row.type === "income" ? "success.main" : "error.main",
								}}
							>
								{amountText(row)}
							</TableCell>
							<TableCell
								align="right"
								sx={{ whiteSpace: "nowrap", fontVariantNumeric: "tabular-nums" }}
							>
								{row.balance_after === null ? "—" : formatMoney(row.balance_after, row.currency)}
							</TableCell>
							<TableCell>
								<RowChips row={row} bank={bank} />
							</TableCell>
							<TableCell align="right">
								<RowAction row={row} />
							</TableCell>
						</TableRow>
					)}
					renderCard={(row) => (
						<MobileCard
							primary={<Typography variant="body2">{row.description}</Typography>}
							secondary={
								<Typography variant="caption" sx={{ color: "text.secondary", display: "block" }}>
									{whenText(row)} · {row.bank_kind}
								</Typography>
							}
							end={
								<Typography
									variant="body2"
									sx={{
										fontVariantNumeric: "tabular-nums",
										color: row.type === "income" ? "success.main" : "error.main",
									}}
								>
									{amountText(row)}
								</Typography>
							}
							meta={<RowChips row={row} bank={bank} />}
							actions={<RowAction row={row} />}
							onOpen={opens(row) ? () => onOpen(row.transaction_id) : undefined}
						/>
					)}
				/>
			)}
			<TablePager
				total={total}
				page={page}
				pageSize={pageSize}
				onPageChange={onPage}
				onPageSizeChange={onPageSize}
			/>
		</TableCard>
	);
});

export default AccountBankLedger;
