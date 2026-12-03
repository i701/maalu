import CheckIcon from "@mui/icons-material/Check";
import CloseIcon from "@mui/icons-material/Close";
import EditOutlinedIcon from "@mui/icons-material/EditOutlined";
import ExpandMoreIcon from "@mui/icons-material/ExpandMore";
import KeyOutlinedIcon from "@mui/icons-material/KeyOutlined";
import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import Collapse from "@mui/material/Collapse";
import Typography from "@mui/material/Typography";
import { memo, useState } from "react";
import ShapeTile from "#/components/ShapeTile";
import IconSymbol from "#/components/Symbol";
import { approvalHeadline, createsNote, isEditable } from "#/lib/approvals";
import { formatAgo } from "#/lib/format";
import { ACCENT } from "#/lib/m3";
import { morph } from "#/lib/shape";
import type { Approval } from "#/types/api";
import ApprovalPreview from "./ApprovalPreview";
import SentFields from "./SentFields";

const AMBER_INK = `color-mix(in oklab, ${ACCENT.amber} 70%, var(--md-sys-color-on-surface))`;

/** A change an API key asked for. Who asked and when, then what approving gives (a transaction
 * drawn as it will be, or the fields sent), a warning when it would also make a category or
 * vendor by name, and Approve or Reject. Nothing has changed yet. */
const ApprovalCard = memo(function ApprovalCard({
	approval,
	baseCurrency,
	busy,
	onApprove,
	onEdit,
	onReject,
}: {
	approval: Approval;
	baseCurrency: string;
	busy: boolean;
	onApprove: (approval: Approval) => void;
	/** Opens the transaction form on it: saving changes the request, approving still makes it. */
	onEdit: (approval: Approval) => void;
	onReject: (approval: Approval) => void;
}) {
	const [showSent, setShowSent] = useState(false);
	const preview = approval.preview;
	const note = createsNote(approval);
	const headingId = `approval-${approval.id}`;

	return (
		<Box
			component="li"
			aria-labelledby={headingId}
			sx={{
				p: 2.5,
				...morph("xl"),
				bgcolor: "var(--md-sys-color-surface-container-low)",
				display: "grid",
				gap: 2,
			}}
		>
			<Box sx={{ display: "flex", alignItems: "center", gap: 1.5 }}>
				<ShapeTile shape={2} accent={ACCENT.orange} size={40}>
					<KeyOutlinedIcon fontSize="small" />
				</ShapeTile>
				<Box sx={{ minWidth: 0 }}>
					<Typography id={headingId} component="h2" sx={{ fontWeight: 600, fontSize: 16 }}>
						{approvalHeadline(approval)}
					</Typography>
					<Typography variant="body2" sx={{ color: "text.secondary" }}>
						Asked by {approval.key_name} · {formatAgo(approval.created_at)}
					</Typography>
				</Box>
			</Box>

			{preview ? (
				<ApprovalPreview approval={approval} t={preview} baseCurrency={baseCurrency} />
			) : (
				<SentFields details={approval.details} />
			)}

			{note && (
				<Box
					role="note"
					sx={{
						display: "flex",
						gap: 1,
						alignItems: "flex-start",
						p: 1.25,
						borderRadius: "var(--shape-md)",
						color: AMBER_INK,
						bgcolor: `color-mix(in oklab, ${ACCENT.amber} 14%, var(--md-sys-color-surface-container-low))`,
					}}
				>
					<IconSymbol name="warning" size={18} />
					<Typography variant="body2">{note}</Typography>
				</Box>
			)}

			<Box sx={{ display: "flex", alignItems: "center", gap: 1, flexWrap: "wrap" }}>
				<Button
					variant="contained"
					startIcon={<CheckIcon />}
					disabled={busy}
					onClick={() => onApprove(approval)}
				>
					Approve
				</Button>
				{isEditable(approval) && (
					<Button
						variant="outlined"
						startIcon={<EditOutlinedIcon />}
						disabled={busy}
						onClick={() => onEdit(approval)}
					>
						Edit
					</Button>
				)}
				<Button
					color="inherit"
					startIcon={<CloseIcon />}
					disabled={busy}
					onClick={() => onReject(approval)}
				>
					Reject
				</Button>
				{preview && approval.details.length > 0 && (
					<Button
						color="inherit"
						size="small"
						aria-expanded={showSent}
						aria-controls={`${headingId}-sent`}
						onClick={() => setShowSent((open) => !open)}
						endIcon={
							<ExpandMoreIcon
								sx={{
									transition: "transform 200ms",
									transform: showSent ? "rotate(180deg)" : "none",
								}}
							/>
						}
						sx={{ ml: "auto", color: "text.secondary" }}
					>
						What was sent
					</Button>
				)}
			</Box>

			{preview && (
				<Collapse in={showSent} id={`${headingId}-sent`} unmountOnExit>
					<SentFields details={approval.details} />
				</Collapse>
			)}
		</Box>
	);
});

export default ApprovalCard;
