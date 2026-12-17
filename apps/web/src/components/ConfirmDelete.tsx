import Alert from "@mui/material/Alert";
import Button from "@mui/material/Button";
import Dialog from "@mui/material/Dialog";
import DialogActions from "@mui/material/DialogActions";
import DialogContent from "@mui/material/DialogContent";
import DialogContentText from "@mui/material/DialogContentText";
import DialogTitle from "@mui/material/DialogTitle";
import { useLastDefined } from "#/lib/motion";
import { useSheet } from "#/lib/sheet";
import { useAction } from "#/lib/use-action";
import type { ApiResult } from "#/types/api";
import { useNotify } from "./Notify";
import Reveal from "./Reveal";

export default function ConfirmDelete({
	title,
	message,
	onConfirm,
	onClose,
	confirmLabel = "Delete",
	doneMessage = "Deleted",
}: {
	title: string;
	message: string;
	onConfirm: () => Promise<ApiResult<void>>;
	onClose: () => void;
	/** The red button, for example "Move to trash". */
	confirmLabel?: string;
	/** What the confirmation toast says; a function when it depends on the answer (asked after
	 * `onConfirm` succeeded): how many of a selection went, and why the rest did not. */
	doneMessage?: string | (() => { text: string; severity: "success" | "warning" });
}) {
	const { run, pending, error } = useAction();
	const notify = useNotify();
	const sheet = useSheet(onClose);
	const shownError = useLastDefined(error); // keeps the text while the alert closes

	return (
		<Dialog
			open={sheet.open}
			onClose={sheet.close}
			maxWidth="xs"
			aria-labelledby="confirm-title"
			slotProps={{ transition: { onExited: sheet.onExited } }}
		>
			<DialogTitle id="confirm-title">{title}</DialogTitle>
			<DialogContent>
				<DialogContentText>{message}</DialogContentText>
				<Reveal in={Boolean(error)}>
					<Alert severity="error" sx={{ mt: 2 }}>
						{shownError}
					</Alert>
				</Reveal>
			</DialogContent>
			<DialogActions sx={{ px: 3, pb: 2 }}>
				<Button onClick={sheet.close} color="inherit">
					Cancel
				</Button>
				<Button
					color="error"
					variant="contained"
					loading={pending}
					onClick={async () => {
						if (await run(onConfirm)) {
							const done =
								typeof doneMessage === "function"
									? doneMessage()
									: { text: doneMessage, severity: "success" as const };
							notify(done.text, done.severity);
							sheet.close();
						}
					}}
				>
					{confirmLabel}
				</Button>
			</DialogActions>
		</Dialog>
	);
}
