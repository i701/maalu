import { zodResolver } from "@hookform/resolvers/zod";
import Stack from "@mui/material/Stack";
import Typography from "@mui/material/Typography";
import { useForm, useWatch } from "react-hook-form";
import { z } from "zod";
import { useSheet } from "#/lib/sheet";
import { useAction } from "#/lib/use-action";
import { setReadFromFn } from "#/server/bank-connections";
import type { BankConnection } from "#/types/api";
import FormDialog from "../FormDialog";
import FormSwitch from "../FormSwitch";
import FormTextField from "../FormTextField";

const schema = z
	.object({ everything: z.boolean(), read_from: z.string() })
	.superRefine((v, ctx) => {
		if (!v.everything && !z.iso.date().safeParse(v.read_from).success)
			ctx.addIssue({ code: "custom", path: ["read_from"], message: "Choose a day" });
	});

/** How far back the bank ledger reads this connection: everything the bank keeps (BML: about a
 * year), or from a day. An earlier start is read on the next read. */
export default function ReadFromDialog({
	connection,
	onClose,
}: {
	connection: BankConnection;
	onClose: () => void;
}) {
	const { run, pending, error } = useAction();
	const sheet = useSheet(onClose);
	const { control, handleSubmit } = useForm({
		resolver: zodResolver(schema),
		defaultValues: { everything: !connection.read_from, read_from: connection.read_from ?? "" },
	});
	const everything = useWatch({ control, name: "everything" });

	async function submit(values: z.output<typeof schema>) {
		const read_from = values.everything ? null : values.read_from;
		if (await run(() => setReadFromFn({ data: { id: connection.id, read_from } }))) sheet.close();
	}

	return (
		<FormDialog
			title="Read the bank from"
			error={error}
			pending={pending}
			onSubmit={handleSubmit(submit)}
			sheet={sheet}
			maxWidth="xs"
		>
			<Stack sx={{ gap: 2 }}>
				<Typography variant="body2" sx={{ color: "text.secondary" }}>
					The rows read wait for review on the Import page. An earlier start is read on the next
					read.
				</Typography>
				<FormSwitch
					control={control}
					name="everything"
					label="Everything the bank keeps (about a year)"
				/>
				{!everything && (
					<FormTextField
						control={control}
						name="read_from"
						label="From"
						type="date"
						slotProps={{ inputLabel: { shrink: true } }}
					/>
				)}
			</Stack>
		</FormDialog>
	);
}
