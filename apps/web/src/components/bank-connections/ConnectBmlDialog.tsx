import { zodResolver } from "@hookform/resolvers/zod";
import Stack from "@mui/material/Stack";
import Typography from "@mui/material/Typography";
import { useForm } from "react-hook-form";
import type { z } from "zod";
import { useSheet } from "#/lib/sheet";
import { useAction } from "#/lib/use-action";
import { bmlConnectionSchema, connectBmlFn } from "#/server/bank-connections";
import FormDialog from "../FormDialog";
import FormTextField from "../FormTextField";

/** Connect BML with the device id and refresh token `just bml-link` prints. Maalu never sees the
 * BML password or the authenticator secret. */
export default function ConnectBmlDialog({ onClose }: { onClose: () => void }) {
	const { run, pending, error } = useAction();
	const sheet = useSheet(onClose);
	const { control, handleSubmit } = useForm({
		resolver: zodResolver(bmlConnectionSchema),
		defaultValues: { device_id: "", refresh_token: "" },
	});

	async function submit(values: z.output<typeof bmlConnectionSchema>) {
		if (await run(() => connectBmlFn({ data: values }))) sheet.close();
	}

	return (
		<FormDialog
			title="Connect BML"
			error={error}
			pending={pending}
			onSubmit={handleSubmit(submit)}
			sheet={sheet}
			fullWidth
			submitLabel="Connect"
		>
			<Stack sx={{ gap: 2 }}>
				<Typography variant="body2" sx={{ color: "text.secondary" }}>
					Sign in to BML Internet Banking in your browser, run <code>just bml-link</code> on the
					Maalu server and follow it, then paste the device id and refresh token it prints. Maalu
					tries them at once and keeps them encrypted. It can read your accounts but not move money.
					Don&apos;t use this refresh token anywhere else: BML may replace it.
				</Typography>
				<FormTextField
					control={control}
					name="device_id"
					label="Device id"
					autoComplete="off"
					slotProps={{ htmlInput: { spellCheck: false } }}
				/>
				<FormTextField
					control={control}
					name="refresh_token"
					label="Refresh token"
					autoComplete="off"
					multiline
					minRows={3}
					slotProps={{ htmlInput: { spellCheck: false } }}
				/>
			</Stack>
		</FormDialog>
	);
}
