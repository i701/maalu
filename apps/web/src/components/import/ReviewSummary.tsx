import Alert from "@mui/material/Alert";
import FormControlLabel from "@mui/material/FormControlLabel";
import Stack from "@mui/material/Stack";
import Switch from "@mui/material/Switch";
import Typography from "@mui/material/Typography";
import { formatMoney } from "#/lib/format";
import { balanceNote, plural, type Counts } from "#/lib/imports";
import SwitchHint from "../SwitchHint";
import type { ImportPreview } from "#/types/api";

/** What the import will do, whether the balance agrees with the statement, and any error. For an
 * account with no transactions yet it offers (on by default) to start the account where the
 * statement starts, so its balance matches after the import. */
export default function ReviewSummary({
	preview,
	filename,
	counts,
	error,
	startAtOpening,
	onStartAtOpening,
	changed,
}: {
	preview: ImportPreview;
	filename: string;
	counts: Counts;
	error: string | null;
	startAtOpening: boolean;
	onStartAtOpening: (on: boolean) => void;
	/** Rows left out or brought in since the review opened (`decisionsChanged`). */
	changed: boolean;
}) {
	const note = balanceNote(preview, startAtOpening, changed);
	const opening = preview.opening_suggestion;
	return (
		<Stack sx={{ gap: 2, mb: 2 }}>
			<Typography variant="body2" sx={{ color: "text.secondary" }}>
				{filename} · {preview.account.name} · {plural(preview.rows.length, "row")}
			</Typography>
			<Alert severity="info">
				{plural(counts.toImport, "row")} will be imported
				{counts.alreadyThere > 0 && `, ${counts.alreadyThere} already imported`}
				{counts.leftOut > 0 && `, ${counts.leftOut} left out`}.
				{counts.uncategorised > 0 &&
					` ${plural(counts.uncategorised, "row")} will go in "Uncategorized" until you give them a category.`}
			</Alert>
			{opening != null && (
				<div>
					<FormControlLabel
						control={<Switch checked={startAtOpening} onChange={(_, on) => onStartAtOpening(on)} />}
						label={`Start ${preview.account.name} at ${formatMoney(opening, preview.account.currency)}`}
					/>
					<SwitchHint>
						What the statement says the account held before its first row. The account has no
						transactions yet, so starting it there makes its balance match after the import.
					</SwitchHint>
				</div>
			)}
			{note && (
				<Alert
					severity={
						(startAtOpening && opening != null ? preview.opening_matches : preview.balance_matches)
							? "success"
							: "warning"
					}
				>
					{note}
				</Alert>
			)}
			{error && <Alert severity="error">{error}</Alert>}
		</Stack>
	);
}
