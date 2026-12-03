import Box from "@mui/material/Box";
import Typography from "@mui/material/Typography";
import { memo } from "react";
import CategoryDot from "#/components/CategoryDot";
import { TagChips } from "#/components/TagChip";
import TonalChip from "#/components/TonalChip";
import { TxAmount, TxMethodChip } from "#/components/transactions/TxParts";
import { isNew } from "#/lib/approvals";
import { cardText } from "#/lib/cards";
import { formatWhen } from "#/lib/format";
import { ACCENT } from "#/lib/m3";
import { txCategories, txRowTitle } from "#/lib/tx-display";
import type { Approval, Transaction } from "#/types/api";

/** The transaction as approving would make (or leave) it, drawn as the transaction it will be:
 * what it is for, the amount as the card's one big figure, then the category, how it is paid, the
 * day and the account. A vendor or category approving would create is tagged "New", so a typo
 * is seen before it becomes one. */
const ApprovalPreview = memo(function ApprovalPreview({
	approval,
	t,
	baseCurrency,
}: {
	approval: Approval;
	t: Transaction;
	baseCurrency: string;
}) {
	const where =
		t.type === "transfer"
			? null
			: [t.account?.name, t.card ? cardText(t.card) : null].filter(Boolean).join(" · ");

	return (
		<Box
			sx={{
				p: 2,
				borderRadius: "var(--shape-lg)",
				bgcolor: "var(--md-sys-color-surface-container)",
				display: "grid",
				gap: 1.25,
			}}
		>
			<Box
				sx={{
					display: "flex",
					justifyContent: "space-between",
					alignItems: "flex-start",
					gap: 2,
					flexWrap: "wrap",
				}}
			>
				<Box sx={{ minWidth: 0, flex: "1 1 12rem" }}>
					<Box sx={{ display: "flex", alignItems: "center", gap: 1, flexWrap: "wrap" }}>
						<Typography sx={{ fontWeight: 600, fontSize: 18, overflowWrap: "anywhere" }}>
							{txRowTitle(t)}
						</Typography>
						{isNew(approval, "vendor", t.vendor?.name) && (
							<TonalChip accent={ACCENT.amber} label="New vendor" />
						)}
					</Box>
					{t.vendor && t.description && (
						<Typography variant="body2" sx={{ color: "text.secondary", overflowWrap: "anywhere" }}>
							{t.description}
						</Typography>
					)}
				</Box>
				<Box
					sx={{
						ml: "auto",
						textAlign: "right",
						// the card's one big figure: red for spending, green for income
						"& .MuiTypography-body2:first-of-type": {
							fontSize: "clamp(1.6rem, 5vw, 2.1rem)",
							lineHeight: 1,
							letterSpacing: "-0.03em",
							"--figure-weight": 600,
						},
					}}
				>
					<TxAmount t={t} baseCurrency={baseCurrency} coloured />
				</Box>
			</Box>

			<Box sx={{ display: "flex", alignItems: "center", gap: 1, flexWrap: "wrap" }}>
				{t.type !== "transfer" && (
					<Box sx={{ display: "inline-flex", alignItems: "center", gap: 0.75 }}>
						{t.splits.length <= 1 && t.category_color && <CategoryDot color={t.category_color} />}
						<Typography variant="body2" sx={{ fontWeight: 500 }}>
							{txCategories(t)}
						</Typography>
						{isNew(approval, "category", t.category) && (
							<TonalChip accent={ACCENT.amber} label="New category" />
						)}
					</Box>
				)}
				<TxMethodChip t={t} />
				{t.planned && <TonalChip accent={ACCENT.blue} label="Planned" />}
				<TagChips tags={t.tags} />
			</Box>

			<Typography variant="body2" sx={{ color: "text.secondary" }}>
				{[formatWhen(t.transaction_date, t.transaction_time), where].filter(Boolean).join(" · ")}
			</Typography>
		</Box>
	);
});

export default ApprovalPreview;
