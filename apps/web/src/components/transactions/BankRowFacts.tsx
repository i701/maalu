import ExpandMoreIcon from "@mui/icons-material/ExpandMore";
import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import Collapse from "@mui/material/Collapse";
import Typography from "@mui/material/Typography";
import { useEffect, useId, useState } from "react";
import FieldTable from "#/components/FieldTable";
import { bankRowFn } from "#/server/bank-connections";

/**
 * What the bank sent for an imported transaction (its row in the bank ledger: codes, account
 * numbers, the channel), folded away under a button so the note can stay short. Nothing for a
 * transaction no bank row backs. Give it `key={transaction.id}`, so another transaction starts over.
 */
export default function BankRowFacts({ transactionId }: { transactionId: string }) {
	const id = useId();
	// null while it is asked for
	const [found, setFound] = useState<Awaited<ReturnType<typeof bankRowFn>> | null>(null);
	const [open, setOpen] = useState(false);

	useEffect(() => {
		let current = true;
		bankRowFn({ data: { transaction_id: transactionId } }).then(
			(res) => current && setFound(res),
			() => current && setFound({ ok: false, status: 0, error: "Could not reach Maalu" }),
		);
		return () => {
			current = false;
		};
	}, [transactionId]);

	if (!found) return null; // still asking
	if (!found.ok)
		return (
			<Typography variant="caption" sx={{ display: "block", pt: 1, color: "text.secondary" }}>
				What the bank sent could not be loaded: {found.error}
			</Typography>
		);
	const row = found.data;
	if (!row) return null; // no bank row backs it
	return (
		<Box sx={{ pt: 1 }}>
			<Button
				color="inherit"
				size="small"
				aria-expanded={open}
				aria-controls={`${id}-raw`}
				onClick={() => setOpen((was) => !was)}
				endIcon={
					<ExpandMoreIcon
						sx={{ transition: "transform 200ms", transform: open ? "rotate(180deg)" : "none" }}
					/>
				}
				sx={{ ml: -1, color: "text.secondary" }}
			>
				What {row.bank.toUpperCase()} sent
			</Button>
			<Collapse in={open} id={`${id}-raw`} unmountOnExit>
				<Box sx={{ pt: 0.5, pb: 1 }}>
					<FieldTable
						label={`What ${row.bank.toUpperCase()} sent`}
						rows={row.fields.map((field) => ({ name: field.name, value: field.text }))}
					/>
				</Box>
			</Collapse>
		</Box>
	);
}
