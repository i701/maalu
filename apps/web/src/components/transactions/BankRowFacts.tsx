import ExpandMoreIcon from "@mui/icons-material/ExpandMore";
import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import Collapse from "@mui/material/Collapse";
import Typography from "@mui/material/Typography";
import { Fragment, useEffect, useId, useState } from "react";
import { bankRowFn } from "#/server/bank-connections";

/**
 * What the bank sent for an imported transaction (its row in the bank ledger: codes, account
 * numbers, the channel), folded away under a button so the note can stay short. Nothing for a
 * transaction no bank row backs. Give it `key={transaction.id}`, so another transaction starts over.
 */
export default function BankRowFacts({ transactionId }: { transactionId: string }) {
	const id = useId();
	const [row, setRow] = useState<Awaited<ReturnType<typeof bankRowFn>>>(null);
	const [open, setOpen] = useState(false);

	useEffect(() => {
		let current = true;
		void bankRowFn({ data: { transaction_id: transactionId } }).then((res) => {
			if (current) setRow(res);
		});
		return () => {
			current = false;
		};
	}, [transactionId]);

	if (!row) return null;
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
				<Box
					component="dl"
					sx={{
						display: "grid",
						gridTemplateColumns: "104px minmax(0, 1fr)",
						columnGap: 1.5,
						rowGap: 0.75,
						m: 0,
						py: 1,
					}}
				>
					{row.fields.map((field) => (
						<Fragment key={field.name}>
							<Typography component="dt" variant="body2" sx={{ color: "text.secondary" }}>
								{field.name}
							</Typography>
							<Typography component="dd" variant="body2" sx={{ m: 0, overflowWrap: "anywhere" }}>
								{field.text}
							</Typography>
						</Fragment>
					))}
				</Box>
			</Collapse>
		</Box>
	);
}
