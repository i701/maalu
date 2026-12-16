import { zodResolver } from "@hookform/resolvers/zod";
import DownloadIcon from "@mui/icons-material/Download";
import RefreshIcon from "@mui/icons-material/Refresh";
import UploadFileIcon from "@mui/icons-material/UploadFile";
import Alert from "@mui/material/Alert";
import Button from "@mui/material/Button";
import Card from "@mui/material/Card";
import CardContent from "@mui/material/CardContent";
import Stack from "@mui/material/Stack";
import TextField from "@mui/material/TextField";
import Typography from "@mui/material/Typography";
import { useRef, useState } from "react";
import { Controller, useForm, useWatch } from "react-hook-form";
import { z } from "zod";
import { formatMoney, todayIso } from "#/lib/format";
import { accountForFilename } from "#/lib/imports";
import { useAction } from "#/lib/use-action";
import { fetchBankRowsFn } from "#/server/bank-connections";
import { useReadNow } from "../bank-connections/useReadNow";
import type { Account, BankConnection, ImportPreview } from "#/types/api";
import AccountPicker from "../transaction-form/AccountPicker";

const schema = z.object({ account_id: z.string(), since: z.string() });

/** The bank connection that reads an account's rows, and the bank account it is there. */
function fetchableFrom(connections: BankConnection[], accountId: string) {
	for (const connection of connections) {
		const link = connection.accounts.find((a) => a.can_fetch && a.account_id === accountId);
		if (link) return { connection, link };
	}
	return null;
}

/** Step one: say which account a statement belongs to and pick the file. The API reads it and
 * answers with what is inside (nothing is saved yet). The account is guessed from the file name
 * when it contains an account's number. For an account a bank connection reaches, the rows read
 * from the bank (the bank ledger, read every 3 hours or with Read now) go into the same review. */
export default function UploadCard({
	accounts,
	connections,
	onPreview,
}: {
	accounts: Account[];
	connections: BankConnection[];
	onPreview: (preview: ImportPreview, filename: string) => void;
}) {
	const picker = useRef<HTMLInputElement>(null);
	const form = useForm({
		resolver: zodResolver(schema),
		mode: "onChange", // picking an account clears "choose the account" at once
		defaultValues: { account_id: "", since: "" },
	});
	const [busy, setBusy] = useState(false);
	const [error, setError] = useState<string | null>(null);
	const [accountId, since] = useWatch({ control: form.control, name: ["account_id", "since"] });
	const bank = fetchableFrom(connections, accountId);
	const fetching = useAction();
	const reading = useReadNow();

	/** The account's rows waiting for review, from the ledger. */
	async function fetchFromBank() {
		if (!bank) return;
		setError(null);
		fetching.setError(null);
		setBusy(true);
		try {
			const res = await fetchBankRowsFn({
				data: { id: bank.connection.id, account_id: accountId, since: since || undefined },
			});
			if (res.ok)
				onPreview(
					res.data,
					`${bank.connection.bank.toUpperCase()} ${bank.link.number} ${todayIso()}`,
				);
			else await fetching.fail(res);
		} catch {
			setError("Could not open the rows from the bank.");
		} finally {
			setBusy(false);
		}
	}

	/** The file is the submit: the account is the one chosen, or the one its name points at. */
	async function read(file: File) {
		const chosen = form.getValues("account_id") || accountForFilename(accounts, file.name)?.id;
		if (!chosen) {
			form.setError("account_id", {
				message: "Choose the account this statement belongs to first",
			});
			return;
		}
		form.setValue("account_id", chosen);
		form.clearErrors("account_id");
		setBusy(true);
		setError(null);
		try {
			const res = await fetch(`/api/imports/preview?account_id=${chosen}`, {
				method: "POST",
				body: file,
			});
			if (!res.ok) {
				const failure = await res.json().catch(() => null);
				setError(
					typeof failure?.detail === "string" ? failure.detail : "That file could not be read.",
				);
				return;
			}
			const preview: ImportPreview = await res.json();
			onPreview(preview, file.name);
		} catch {
			setError("That file could not be read.");
		} finally {
			setBusy(false);
		}
	}

	return (
		<Card>
			<CardContent>
				<Stack sx={{ gap: 2 }}>
					<Typography variant="subtitle1">Import a bank statement</Typography>
					<Typography variant="body2" sx={{ color: "text.secondary" }}>
						Choose the account, then the CSV you downloaded from BML or MIB. You review everything
						before anything is saved.
					</Typography>
					<Controller
						name="account_id"
						control={form.control}
						render={({ field }) => (
							<AccountPicker
								accounts={accounts}
								label="Account"
								value={field.value}
								onChange={field.onChange}
								helperText="Or leave it and pick the file: the account is found from its number in the file name"
							/>
						)}
					/>
					{bank && (
						<>
							<Typography variant="body2" sx={{ color: "text.secondary" }}>
								{bank.link.waiting
									? `${bank.link.waiting} ${bank.link.waiting === 1 ? "row" : "rows"} read from ${bank.connection.bank.toUpperCase()} ${bank.link.waiting === 1 ? "is" : "are"} waiting for review.`
									: `Nothing from ${bank.connection.bank.toUpperCase()} is waiting for review.`}
								{Number(bank.link.held) > 0 &&
									` ${formatMoney(bank.link.held, bank.link.currency)} is held at the bank (card payments not booked yet).`}
							</Typography>
							<Controller
								name="since"
								control={form.control}
								render={({ field }) => (
									<TextField
										{...field}
										label="Only rows from (optional)"
										type="date"
										helperText="Leave it empty to review every row waiting"
										slotProps={{ inputLabel: { shrink: true } }}
									/>
								)}
							/>
						</>
					)}
					{(error ?? fetching.error ?? reading.error) && (
						<Alert severity="error">{error ?? fetching.error ?? reading.error}</Alert>
					)}
					<Stack direction="row" sx={{ gap: 1, flexWrap: "wrap" }}>
						<Button
							variant="contained"
							startIcon={<UploadFileIcon />}
							disabled={busy || accounts.length === 0}
							onClick={() => picker.current?.click()}
						>
							{busy ? "Reading…" : "Choose statement (CSV)"}
						</Button>
						{bank && (
							<Button
								variant="outlined"
								startIcon={<DownloadIcon />}
								disabled={busy || !bank.link.waiting}
								onClick={() => void fetchFromBank()}
							>
								Review rows from {bank.connection.bank.toUpperCase()}
							</Button>
						)}
						{bank && (
							<Button
								startIcon={<RefreshIcon />}
								loading={reading.reading}
								disabled={busy}
								onClick={() => void reading.readNow(bank.connection)}
							>
								Read now
							</Button>
						)}
					</Stack>
					<input
						ref={picker}
						type="file"
						accept=".csv,text/csv"
						hidden
						onChange={(e) => {
							const file = e.target.files?.[0];
							e.target.value = ""; // so the same file can be chosen again
							if (file) void read(file);
						}}
					/>
				</Stack>
			</CardContent>
		</Card>
	);
}
