import AddIcon from "@mui/icons-material/Add";
import Button from "@mui/material/Button";
import Card from "@mui/material/Card";
import CardContent from "@mui/material/CardContent";
import Chip from "@mui/material/Chip";
import Stack from "@mui/material/Stack";
import Typography from "@mui/material/Typography";
import { useRouter } from "@tanstack/react-router";
import { memo, useState } from "react";
import { formatAgo } from "#/lib/format";
import { useAction } from "#/lib/use-action";
import { listBankAccountsAgainFn, removeBankConnectionFn } from "#/server/bank-connections";
import type { BankAccountLink, BankConnection } from "#/types/api";
import ConfirmDelete from "../ConfirmDelete";
import { ROW_FILL } from "../ResponsiveTable";
import ConnectBmlDialog from "./ConnectBmlDialog";

/** Where a bank account's rows go in Maalu, in a few words. */
function linkText(link: BankAccountLink): string {
	if (!link.can_fetch) return "Cards and loans are not fetched yet";
	return link.account_name
		? `Goes into ${link.account_name}`
		: "No Maalu account has this number yet";
}

const ConnectionRow = memo(function ConnectionRow({
	connection,
	onRemove,
}: {
	connection: BankConnection;
	onRemove: (c: BankConnection) => void;
}) {
	const listing = useAction();
	const router = useRouter();

	async function listAgain() {
		const listed = await listing.run(() =>
			listBankAccountsAgainFn({ data: { id: connection.id } }),
		);
		// a refusal is noted on the connection ("Connect again"): show it beside the error
		if (!listed) await router.invalidate();
	}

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
					? `Last fetched ${formatAgo(connection.last_fetched_at)}`
					: "Not fetched yet"}
			</Typography>
			{connection.last_error && (
				<Typography variant="body2" sx={{ color: "error.main" }}>
					{connection.last_error}
				</Typography>
			)}
			{connection.accounts.map((a) => (
				<Typography key={a.number} variant="caption" sx={{ color: "text.secondary" }}>
					{a.name || a.kind} · {a.number} · {a.currency} — {linkText(a)}
				</Typography>
			))}
			{connection.accounts.length === 0 && (
				<Typography variant="caption" sx={{ color: "text.secondary" }}>
					BML did not say which accounts this sign-in reaches, so there is nothing to fetch yet.
				</Typography>
			)}
			{listing.error && (
				<Typography variant="body2" sx={{ color: "error.main" }}>
					{listing.error}
				</Typography>
			)}
			<Stack direction="row" sx={{ gap: 0.5, mt: 0.5, ml: -1 }}>
				{connection.accounts.length === 0 && (
					<Button size="small" loading={listing.pending} onClick={listAgain}>
						List accounts again
					</Button>
				)}
				<Button size="small" color="error" onClick={() => onRemove(connection)}>
					Remove
				</Button>
			</Stack>
		</Stack>
	);
});

/** The Settings card for bank connections: what each reaches and where its rows go. Rows are
 * fetched on the Import page and reviewed there like a statement. */
export default function BankConnectionsCard({ connections }: { connections: BankConnection[] }) {
	const [connecting, setConnecting] = useState(false);
	const [removing, setRemoving] = useState<BankConnection | null>(null);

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
							Fetch new rows straight from your bank on the Import page, instead of downloading a
							statement. A bank account is matched to yours by its number.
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
							<ConnectionRow key={c.id} connection={c} onRemove={setRemoving} />
						))}
					</Stack>
				)}
			</CardContent>

			{connecting && <ConnectBmlDialog onClose={() => setConnecting(false)} />}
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
