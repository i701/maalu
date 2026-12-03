import Box from "@mui/material/Box";
import { memo } from "react";
import { sentValue } from "#/lib/approvals";
import type { Approval } from "#/types/api";

const LINE = "1px solid color-mix(in srgb, var(--md-sys-color-outline-variant) 70%, transparent)";

/** Every field an API key sent, with names in place of ids, as a compact two-column table: the
 * field on a quiet tinted column, the value as the rest of the app writes it. The whole request,
 * for what the preview does not show, or for a change that is not one transaction. */
const SentFields = memo(function SentFields({ details }: { details: Approval["details"] }) {
	return (
		<Box
			component="table"
			aria-label="What the key sent"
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
				{details.map((d) => (
					<tr key={d.label}>
						<th scope="row">{d.label}</th>
						<td>
							{d.value === "(cleared)" ? (
								<Box component="span" sx={{ color: "text.secondary", fontStyle: "italic" }}>
									Cleared
								</Box>
							) : (
								sentValue(d.label, d.value)
							)}
						</td>
					</tr>
				))}
			</tbody>
		</Box>
	);
});

export default SentFields;
