import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import IconButton from "@mui/material/IconButton";
import Popover from "@mui/material/Popover";
import Typography from "@mui/material/Typography";
import { useState, type ReactNode } from "react";
import DateRangeField from "#/components/DateRangeField";
import IconSymbol from "#/components/Symbol";
import { addDays } from "#/lib/budget";
import { isUsableRange, MAX_RANGE_DAYS, spanLabel, type Span } from "#/lib/period";

const labelSx = {
	fontWeight: 500,
	minWidth: { xs: 112, sm: 150 },
	textAlign: "center",
	fontSize: { xs: 14, sm: 16 },
} as const;

/** The header pill: previous and next budget period and, with `onRange`, a custom range of dates.
 * `onPeriod` gets any day of the period to go to, or undefined for the current one. */
export default function PeriodPicker({
	span,
	custom = false,
	isCurrent,
	onPeriod,
	onRange,
	children,
}: {
	span: Span;
	custom?: boolean;
	isCurrent: boolean;
	onPeriod: (on: string | undefined) => void;
	onRange?: (range: Span) => void;
	children?: ReactNode;
}) {
	const [anchor, setAnchor] = useState<HTMLElement | null>(null);
	return (
		<Box
			sx={{
				display: "flex",
				alignItems: "center",
				flexWrap: "wrap",
				justifyContent: "center",
				gap: 0.5,
				px: 0.5,
				minHeight: 40,
				borderRadius: "var(--shape-xl)",
				bgcolor: "var(--md-sys-color-surface-container-low)",
			}}
		>
			{!custom && (
				<IconButton
					color="inherit"
					size="small"
					aria-label="Previous period"
					onClick={() => onPeriod(addDays(span.date_from, -1))}
				>
					<IconSymbol name="chevron_left" size={22} />
				</IconButton>
			)}
			{onRange ? (
				<Button
					color="inherit"
					size="small"
					aria-haspopup="dialog"
					title="Choose a custom range"
					onClick={(e) => setAnchor(e.currentTarget)}
					sx={labelSx}
				>
					<span aria-live="polite">{spanLabel(span, custom)}</span>
					<IconSymbol name="expand_more" size={20} />
				</Button>
			) : (
				<Typography aria-live="polite" sx={labelSx}>
					{spanLabel(span)}
				</Typography>
			)}
			{!custom && (
				<IconButton
					color="inherit"
					size="small"
					aria-label="Next period"
					onClick={() => onPeriod(addDays(span.date_to, 1))}
				>
					<IconSymbol name="chevron_right" size={22} />
				</IconButton>
			)}
			{!isCurrent && (
				<Button color="inherit" size="small" onClick={() => onPeriod(undefined)}>
					Current period
				</Button>
			)}
			{children}
			{onRange && (
				<Popover
					open={anchor !== null}
					anchorEl={anchor}
					onClose={() => setAnchor(null)}
					anchorOrigin={{ vertical: "bottom", horizontal: "center" }}
					transformOrigin={{ vertical: "top", horizontal: "center" }}
					slotProps={{
						paper: { role: "dialog", "aria-label": "Custom range", sx: { p: 2, width: 260 } },
					}}
				>
					<DateRangeField
						presets={false}
						value={custom ? { from: span.date_from, to: span.date_to } : {}}
						onChange={({ from, to }) => {
							if (!from || !to) return;
							const range = { date_from: from, date_to: to };
							if (isUsableRange(range)) onRange(range);
						}}
					/>
					<Typography variant="caption" sx={{ display: "block", mt: 1, color: "text.secondary" }}>
						Pick both dates, at most {MAX_RANGE_DAYS} days apart.
					</Typography>
				</Popover>
			)}
		</Box>
	);
}
