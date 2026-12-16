import Box from "@mui/material/Box";
import { memo } from "react";
import FieldTable from "#/components/FieldTable";
import { sentValue } from "#/lib/approvals";
import type { Approval } from "#/types/api";

/** Every field an API key sent, with names in place of ids, the value as the rest of the app
 * writes it. The whole request, for what the preview does not show, or for a change that is not
 * one transaction. */
const SentFields = memo(function SentFields({ details }: { details: Approval["details"] }) {
	return (
		<FieldTable
			label="What the key sent"
			rows={details.map((d) => ({
				name: d.label,
				value:
					d.value === "(cleared)" ? (
						<Box component="span" sx={{ color: "text.secondary", fontStyle: "italic" }}>
							Cleared
						</Box>
					) : (
						sentValue(d.label, d.value)
					),
			}))}
		/>
	);
});

export default SentFields;
