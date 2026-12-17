import AddIcon from "@mui/icons-material/Add";
import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import Typography from "@mui/material/Typography";
import { useState } from "react";
import { unlinkAccountFn } from "#/server/bank-connections";
import type { Account, BankConnection } from "#/types/api";
import AccountForm from "../AccountForm";
import AdjustBalanceDialog from "../AdjustBalanceDialog";
import ConfirmDelete from "../ConfirmDelete";
import { useReadNow } from "../bank-connections/useReadNow";

/** The buttons at the top of an account's page, with the dialogs they open: change the account,
 * make its balance match the bank, and add a transaction (new ones start in this account). A
 * linked account has Read now instead of adding and adjusting: its bank is the source. */
export default function AccountActions({
	account,
	accounts,
	currencies,
	baseCurrency,
	bank,
	onAdd,
}: {
	account: Account;
	accounts: Account[];
	currencies: string[];
	baseCurrency: string;
	/** The bank sign-in a linked account is read through: Read now reads it. */
	bank?: BankConnection | null;
	onAdd: () => void;
}) {
	const { readNow, reading, error } = useReadNow();
	const [dialog, setDialog] = useState<"edit" | "adjust" | "unlink" | null>(null);
	const archived = account.archived_at !== null;
	// linked to a bank: its transactions and its balance come from the bank, so nothing is added or
	// adjusted here (a planned one can still be added from Transactions)
	const linked = Boolean(account.linked_bank);
	return (
		<Box
			sx={{
				display: "flex",
				gap: { xs: 0.75, md: 1 },
				flexWrap: "wrap",
				// smaller buttons on a phone, so the three fit on one or two short lines
				"& .MuiButton-root": {
					minHeight: { xs: 32, md: undefined },
					px: { xs: 1.5, md: undefined },
					py: { xs: 0.25, md: undefined },
					fontSize: { xs: 13, md: undefined },
				},
			}}
		>
			{!archived && !linked && (
				<Button variant="contained" startIcon={<AddIcon />} onClick={onAdd}>
					Add transaction
				</Button>
			)}
			{linked && bank && (
				<Button variant="contained" loading={reading} onClick={() => void readNow(bank)}>
					Read now
				</Button>
			)}
			<Button variant="contained" onClick={() => setDialog("edit")}>
				Edit account
			</Button>
			{!archived && !linked && (
				<Button variant="contained" onClick={() => setDialog("adjust")}>
					Adjust balance
				</Button>
			)}
			{/* also when no bank connection reaches it any more: it must not stay locked */}
			{linked && <Button onClick={() => setDialog("unlink")}>Unlink</Button>}
			{error && (
				<Typography variant="body2" sx={{ color: "error.main", flexBasis: "100%" }}>
					{error}
				</Typography>
			)}
			{dialog === "unlink" && (
				<ConfirmDelete
					title={`Unlink ${account.name}?`}
					message={`Its rows stop coming in by themselves: new ones wait for review on the Import page, and you can add and change its transactions again. What came from ${account.linked_bank?.toUpperCase() ?? "the bank"} stays.`}
					confirmLabel="Unlink"
					doneMessage="Unlinked"
					onConfirm={() => unlinkAccountFn({ data: { account_id: account.id } })}
					onClose={() => setDialog(null)}
				/>
			)}
			{dialog === "edit" && (
				<AccountForm
					account={account}
					accounts={accounts}
					currencies={currencies}
					baseCurrency={baseCurrency}
					onClose={() => setDialog(null)}
				/>
			)}
			{dialog === "adjust" && (
				<AdjustBalanceDialog account={account} onClose={() => setDialog(null)} />
			)}
		</Box>
	);
}
