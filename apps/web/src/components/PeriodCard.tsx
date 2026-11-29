import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import Card from "@mui/material/Card";
import CardContent from "@mui/material/CardContent";
import Typography from "@mui/material/Typography";
import { useState } from "react";
import type { Budget } from "#/types/api";
import BudgetSettingsDialog from "./BudgetSettingsDialog";

/** Settings' way to the day periods start on: the same setting as on the Budget page. */
export default function PeriodCard({ budget }: { budget: Budget }) {
	const [open, setOpen] = useState(false);
	const day = budget.period_start_day;
	return (
		<Card sx={{ maxWidth: 640 }}>
			<CardContent sx={{ p: { xs: 2.5, sm: 3 } }}>
				<Box sx={{ display: "flex", alignItems: "center", gap: 2, flexWrap: "wrap" }}>
					<Box sx={{ flex: 1, minWidth: 220 }}>
						<Typography variant="subtitle1">Your month</Typography>
						<Typography variant="body2" sx={{ color: "text.secondary" }}>
							{day === 1 ? "Calendar months." : `Periods start on day ${day}.`} The dashboard and
							the budget follow this.
						</Typography>
					</Box>
					<Button color="inherit" onClick={() => setOpen(true)}>
						Change
					</Button>
				</Box>
			</CardContent>
			{open && <BudgetSettingsDialog budget={budget} onClose={() => setOpen(false)} />}
		</Card>
	);
}
