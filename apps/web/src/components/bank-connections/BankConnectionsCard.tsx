import AddIcon from "@mui/icons-material/Add";
import Button from "@mui/material/Button";
import Card from "@mui/material/Card";
import CardContent from "@mui/material/CardContent";
import Chip from "@mui/material/Chip";
import Stack from "@mui/material/Stack";
import Typography from "@mui/material/Typography";
import { memo, useState } from "react";
import { formatAgo, formatDate, formatMoney } from "#/lib/format";
import { removeBankConnectionFn } from "#/server/bank-connections";
import type { BankAccountLink, BankConnection } from "#/types/api";
import ConfirmDelete from "../ConfirmDelete";
import { ROW_FILL } from "../ResponsiveTable";
import ConnectBmlDialog from "./ConnectBmlDialog";
import ReadFromDialog from "./ReadFromDialog";
import { useReadNow } from "./useReadNow";

/** Where a bank account's rows go in Maalu, and what waits, in a few words. */
function linkText(link: BankAccountLink): string {
	if (!link.can_fetch) return "Cards and loans are not read yet";
	const parts = [
		link.account_name ? `Goes into ${link.account_name}` : "No Maalu account has this number yet",
	];
	if (link.waiting) parts.push(`${link.waiting} waiting for review`);
	if (Number(link.held) > 0) parts.push(`${formatMoney(link.held, link.currency)} held`);
	return parts.join(", ");
}

const ConnectionRow = memo(function ConnectionRow({
	connection,
	onReadFrom,
	onRemove,
}: {
	connection: BankConnection;
	onReadFrom: (c: BankConnection) => void;
	onRemove: (c: BankConnection) => void;
}) {
	const { readNow, reading, error } = useReadNow();

	return (
		<Stack sx={{ gap: 0.75, px: 2, py: 1.5, bgcolor: ROW_FILL, borderRadius: "var(--shape-md)" }}>
			<Stack direction="row" sx={{ alignItems: "center", gap: 1, flexWrap: "wrap" }}>
				<Typography sx={{ fontWeight: 500 }}>{connection.bank.toUpperCase()}</Typography>
				{connection.status === "reconnect" && (
					<Chip size="small" color="warning" label="Connect again" />
				)}
			</Stack>
			<Typography variant="body2" sx={{ color: "text.secondary" }}>
				{connection.last_fetched_at
					? `Last read ${formatAgo(connection.last_fetched_at)}`
					: "Not read yet"}
				{connection.read_from
					? ` · from ${formatDate(connection.read_from)}`
					: " · everything the bank keeps"}
			</Typography>
			{(error ?? connection.last_error) && (
				<Typography variant="body2" sx={{ color: "error.main" }}>
					{error ?? connection.last_error}
				</Typography>
			)}
			{connection.accounts.map((a) => (
				<Typography key={a.number} variant="caption" sx={{ color: "text.secondary" }}>
					{a.name || a.kind} · {a.number} · {a.currency} — {linkText(a)}
				</Typography>
			))}
			<Stack direction="row" sx={{ gap: 0.5, mt: 0.5, ml: -1, flexWrap: "wrap" }}>
				<Button size="small" loading={reading} onClick={() => void readNow(connection)}>
					Read now
				</Button>
				<Button size="small" onClick={() => onReadFrom(connection)}>
					Change start
				</Button>
				<Button size="small" color="error" onClick={() => onRemove(connection)}>
					Remove
				</Button>
			</Stack>
		</Stack>
	);
});

/** The Settings card for bank connections: what each reaches, where its rows go and what waits.
 * The bank is read into the bank ledger every 3 hours (or with Read now); the rows are reviewed on
 * the Import page like a statement. */
export default function BankConnectionsCard({ connections }: { connections: BankConnection[] }) {
	const [connecting, setConnecting] = useState(false);
	const [removing, setRemoving] = useState<BankConnection | null>(null);
	const [readingFrom, setReadingFrom] = useState<BankConnection | null>(null);

	return (
		<Card sx={{ maxWidth: 640 }}>
			<CardContent sx={{ p: { xs: 2.5, sm: 3 } }}>
				<Stack
					direction="row"
					sx={{ alignItems: "flex-start", justifyContent: "space-between", gap: 1, mb: 1 }}
				>
					<div>
						<Typography variant="h2" component="h2" sx={{ mb: 0.5 }}>
							Bank connections
						</Typography>
						<Typography variant="body2" sx={{ color: "text.secondary" }}>
							Maalu reads your bank every few hours and keeps what it says, so new rows wait for
							review on the Import page instead of you downloading a statement. A bank account is
							matched to yours by its number.
						</Typography>
					</div>
					<Button
						variant="outlined"
						startIcon={<AddIcon />}
						onClick={() => setConnecting(true)}
						sx={{ flexShrink: 0, whiteSpace: "nowrap" }}
					>
						Connect BML
					</Button>
				</Stack>
				{connections.length === 0 ? (
					<Typography variant="body2" sx={{ color: "text.secondary", py: 1 }}>
						No banks connected.
					</Typography>
				) : (
					<Stack spacing={1}>
						{connections.map((c) => (
							<ConnectionRow
								key={c.id}
								connection={c}
								onReadFrom={setReadingFrom}
								onRemove={setRemoving}
							/>
						))}
					</Stack>
				)}
			</CardContent>

			{connecting && <ConnectBmlDialog onClose={() => setConnecting(false)} />}
			{readingFrom && (
				<ReadFromDialog connection={readingFrom} onClose={() => setReadingFrom(null)} />
			)}
			{removing && (
				<ConfirmDelete
					title={`Remove ${removing.bank.toUpperCase()}?`}
					message="Maalu forgets this sign-in. What you already imported stays."
					confirmLabel="Remove"
					onConfirm={() => removeBankConnectionFn({ data: { id: removing.id } })}
					onClose={() => setRemoving(null)}
					doneMessage="Bank connection removed"
				/>
			)}
		</Card>
	);
}
