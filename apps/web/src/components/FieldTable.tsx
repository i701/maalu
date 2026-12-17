import Box from "@mui/material/Box";
import type { ReactNode } from "react";

const LINE = "1px solid color-mix(in srgb, var(--md-sys-color-outline-variant) 70%, transparent)";

/** Named fields as a compact two-column table: the name on a quiet tinted column, the value
 * beside it. What an API key sent (Pending) and what a bank sent for a transaction (its drawer). */
export default function FieldTable({
	label,
	rows,
}: {
	/** What the table holds, for screen readers. */
	label: string;
	rows: { name: string; value: ReactNode }[];
}) {
	return (
		<Box
			component="table"
			aria-label={label}
			sx={{
				width: "100%",
				borderCollapse: "separate",
				borderSpacing: 0,
				typography: "body2",
				border: LINE,
				borderRadius: "var(--shape-md)",
				overflow: "hidden",
				"& th, & td": {
					px: 1.5,
					py: 0.75,
					textAlign: "left",
					// the field is a size smaller than its value: line them up on the text
					verticalAlign: "baseline",
					borderBottom: LINE,
				},
				"& tr:last-of-type > *": { borderBottom: 0 },
				"& th": {
					width: "1%",
					whiteSpace: "nowrap",
					fontWeight: 500,
					fontSize: "0.8125rem",
					color: "text.secondary",
					bgcolor: "var(--md-sys-color-surface-container)",
				},
				"& td": { overflowWrap: "anywhere", fontVariantNumeric: "tabular-nums" },
			}}
		>
			<tbody>
				{rows.map((row) => (
					<tr key={row.name}>
						<th scope="row">{row.name}</th>
						<td>{row.value}</td>
					</tr>
				))}
			</tbody>
		</Box>
	);
}
