import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import Typography from "@mui/material/Typography";
import { memo } from "react";
import { formatAgo } from "#/lib/format";
import { morph } from "#/lib/shape";
import type { Approval } from "#/types/api";

/** A change an API key asked for: what it is, which key asked, every field it sent, and the two
 * things you can do. Nothing has changed yet. */
const ApprovalCard = memo(function ApprovalCard({
	approval,
	busy,
	onApprove,
	onReject,
}: {
	approval: Approval;
	busy: boolean;
	onApprove: (approval: Approval) => void;
	onReject: (approval: Approval) => void;
}) {
	return (
		<Box
			component="li"
			sx={{
				p: 2.5,
				...morph("xl"),
				bgcolor: "var(--md-sys-color-surface-container-low)",
				display: "grid",
				gap: 1.5,
			}}
		>
			<Box>
				<Typography sx={{ fontWeight: 600, fontSize: 16 }}>{approval.title}</Typography>
				<Typography variant="body2" sx={{ color: "text.secondary" }}>
					Asked by {approval.key_name} · {formatAgo(approval.created_at)}
				</Typography>
			</Box>
			<Box component="dl" sx={{ m: 0, display: "grid", gridTemplateColumns: "auto 1fr", gap: 0.5 }}>
				{approval.details.map((d) => (
					<Box key={d.label} sx={{ display: "contents" }}>
						<Typography component="dt" variant="body2" sx={{ color: "text.secondary", pr: 2 }}>
							{d.label}
						</Typography>
						<Typography component="dd" variant="body2" sx={{ m: 0, overflowWrap: "anywhere" }}>
							{d.value}
						</Typography>
					</Box>
				))}
			</Box>
			<Box sx={{ display: "flex", gap: 1, flexWrap: "wrap" }}>
				<Button variant="contained" disabled={busy} onClick={() => onApprove(approval)}>
					Approve
				</Button>
				<Button color="inherit" disabled={busy} onClick={() => onReject(approval)}>
					Reject
				</Button>
			</Box>
		</Box>
	);
});

export default ApprovalCard;
