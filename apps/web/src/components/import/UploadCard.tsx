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
import { type Control, Controller, useForm, useWatch } from "react-hook-form";
import { z } from "zod";
import { formatMoney, todayIso } from "#/lib/format";
import { accountForFilename } from "#/lib/imports";
import { useAction } from "#/lib/use-action";
import { fetchBankRowsFn } from "#/server/bank-connections";
import { useReadNow } from "../bank-connections/useReadNow";
import type { Account, BankAccountLink, BankConnection, ImportPreview } from "#/types/api";
import AccountPicker from "../transaction-form/AccountPicker";

const schema = z.object({ account_id: z.string(), since: z.string() });
type UploadValues = z.infer<typeof schema>;

/** The bank connection that reads an account's rows, and the bank account it is there: a working
 * one before one that has to be connected again, when two reach the account. */
type Fetchable = { connection: BankConnection; link: BankAccountLink };

function fetchableFrom(connections: BankConnection[], accountId: string): Fetchable | null {
	const working = connections.filter((c) => c.status === "ok");
	for (const connection of [...working, ...connections.filter((c) => c.status !== "ok")]) {
		const link = connection.accounts.find((a) => a.can_fetch && a.account_id === accountId);
		if (link) return { connection, link };
	}
	return null;
}

const UNREADABLE = "That file could not be read.";

/** Send a statement file to the API: what is inside it, or why it could not be read. */
async function readStatement(accountId: string, file: File): Promise<ImportPreview | string> {
	try {
		const res = await fetch(`/api/imports/preview?account_id=${accountId}`, {
			method: "POST",
			body: file,
		});
		if (!res.ok) {
			const failure = await res.json().catch(() => null);
			return typeof failure?.detail === "string" ? failure.detail : UNREADABLE;
		}
		const preview: ImportPreview = await res.json();
		return preview;
	} catch {
		return UNREADABLE;
	}
}

/** What waits from the bank for the chosen account, and the day the review may start from. */
function BankRowsFields({ bank, control }: { bank: Fetchable; control: Control<UploadValues> }) {
	const name = bank.connection.bank.toUpperCase();
	const waiting = bank.link.waiting;
	return (
		<>
			<Typography variant="body2" sx={{ color: "text.secondary" }}>
				{waiting
					? `${waiting} ${waiting === 1 ? "row" : "rows"} read from ${name} ${waiting === 1 ? "is" : "are"} waiting for review.`
					: `Nothing from ${name} is waiting for review.`}
				{Number(bank.link.held) > 0 &&
					` ${formatMoney(bank.link.held, bank.link.currency)} is held at the bank (card payments not booked yet).`}
			</Typography>
			<Controller
				name="since"
				control={control}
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
	);
}

/** Review the bank's waiting rows, or read the bank now. */
function BankButtons({
	bank,
	busy,
	reading,
	onReview,
	onReadNow,
}: {
	bank: Fetchable;
	busy: boolean;
	reading: boolean;
	onReview: () => void;
	onReadNow: () => void;
}) {
	return (
		<>
			<Button
				variant="outlined"
				startIcon={<DownloadIcon />}
				disabled={busy || !bank.link.waiting}
				onClick={onReview}
			>
				Review rows from {bank.connection.bank.toUpperCase()}
			</Button>
			<Button startIcon={<RefreshIcon />} loading={reading} disabled={busy} onClick={onReadNow}>
				Read now
			</Button>
		</>
	);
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
	const shown = error ?? fetching.error ?? reading.error;

	/** The account's rows waiting for review, from the ledger. */
	async function fetchFromBank(from: Fetchable) {
		setError(null);
		fetching.setError(null);
		setBusy(true);
		const res = await fetchBankRowsFn({
			data: { id: from.connection.id, account_id: accountId, since: since || undefined },
		}).catch(() => null);
		setBusy(false);
		if (!res) setError("Could not open the rows from the bank.");
		else if (res.ok)
			onPreview(
				res.data,
				`${from.connection.bank.toUpperCase()} ${from.link.number} ${todayIso()}`,
			);
		else await fetching.fail(res);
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
		const found = await readStatement(chosen, file);
		setBusy(false);
		if (typeof found === "string") setError(found);
		else onPreview(found, file.name);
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
					{bank && <BankRowsFields bank={bank} control={form.control} />}
					{shown && <Alert severity="error">{shown}</Alert>}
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
							<BankButtons
								bank={bank}
								busy={busy}
								reading={reading.reading}
								onReview={() => void fetchFromBank(bank)}
								onReadNow={() => void reading.readNow(bank.connection)}
							/>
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
