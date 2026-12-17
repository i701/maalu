import AddIcon from "@mui/icons-material/Add";
import Button from "@mui/material/Button";
import Card from "@mui/material/Card";
import CardContent from "@mui/material/CardContent";
import Chip from "@mui/material/Chip";
import Stack from "@mui/material/Stack";
import Typography from "@mui/material/Typography";
import { memo, useState } from "react";
import { formatAgo, formatDate, formatMoney } from "#/lib/format";
import { useAction } from "#/lib/use-action";
import { removeBankConnectionFn, unlinkBankAccountFn } from "#/server/bank-connections";
import type { Account, BankAccountLink, BankConnection } from "#/types/api";
import ConfirmDelete from "../ConfirmDelete";
import { ROW_FILL } from "../ResponsiveTable";
import ConnectBmlDialog from "./ConnectBmlDialog";
import LinkBankDialog from "./LinkBankDialog";
import ReadFromDialog from "./ReadFromDialog";
import { useReadNow } from "./useReadNow";

/** Where a bank account's rows go in Maalu, and what waits, in a few words. */
function linkText(link: BankAccountLink): string {
	if (!link.can_fetch) return "Cards and loans are not read yet";
	const parts = [
		link.linked
			? `Linked to ${link.account_name ?? "an account"}${link.linked_since ? ` from ${formatDate(link.linked_since)}` : ""}: new rows come in by themselves`
			: link.account_name
				? `Goes into ${link.account_name}`
				: "No Maalu account has this number yet",
	];
	if (link.waiting) parts.push(`${link.waiting} waiting for review`);
	if (Number(link.held) > 0) parts.push(`${formatMoney(link.held, link.currency)} held`);
	return parts.join(", ");
}

const ConnectionRow = memo(function ConnectionRow({
	connection,
	onReadFrom,
	onRemove,
	onLink,
}: {
	connection: BankConnection;
	onReadFrom: (c: BankConnection) => void;
	onRemove: (c: BankConnection) => void;
	/** Link a bank account: one object, so the card can pass its state setter as it is. */
	onLink: (linking: { connection: BankConnection; link: BankAccountLink }) => void;
}) {
	const { readNow, reading, error: readError } = useReadNow();
	const unlink = useAction();
	const error = readError ?? unlink.error;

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
				<Stack key={a.number} direction="row" sx={{ alignItems: "center", gap: 1 }}>
					<Typography variant="caption" sx={{ color: "text.secondary", flex: 1, minWidth: 0 }}>
						{a.name || a.kind} · {a.number} · {a.currency} — {linkText(a)}
					</Typography>
					{a.can_fetch &&
						(a.linked ? (
							<Button
								size="small"
								loading={unlink.pending}
								onClick={() =>
									void unlink.run(() =>
										unlinkBankAccountFn({ data: { id: connection.id, number: a.number } }),
									)
								}
								sx={{ flexShrink: 0 }}
							>
								Unlink
							</Button>
						) : (
							<Button
								size="small"
								onClick={() => onLink({ connection, link: a })}
								sx={{ flexShrink: 0 }}
							>
								Link
							</Button>
						))}
				</Stack>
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
export default function BankConnectionsCard({
	connections,
	accounts,
}: {
	connections: BankConnection[];
	accounts: Account[];
}) {
	const [connecting, setConnecting] = useState(false);
	const [linking, setLinking] = useState<{
		connection: BankConnection;
		link: BankAccountLink;
	} | null>(null);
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
							matched to yours by its number; link it, and its new rows come in by themselves.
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
								onLink={setLinking}
							/>
						))}
					</Stack>
				)}
			</CardContent>

			{connecting && <ConnectBmlDialog onClose={() => setConnecting(false)} />}
			{linking && (
				<LinkBankDialog
					connection={linking.connection}
					link={linking.link}
					accounts={accounts}
					onClose={() => setLinking(null)}
				/>
			)}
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
