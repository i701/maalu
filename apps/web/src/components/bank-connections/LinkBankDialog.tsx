import { zodResolver } from "@hookform/resolvers/zod";
import MenuItem from "@mui/material/MenuItem";
import Stack from "@mui/material/Stack";
import TextField from "@mui/material/TextField";
import Typography from "@mui/material/Typography";
import { useRef } from "react";
import { Controller, useForm, useWatch } from "react-hook-form";
import { z } from "zod";
import { todayIso } from "#/lib/format";
import { useSheet } from "#/lib/sheet";
import { useAction } from "#/lib/use-action";
import { linkBankAccountFn } from "#/server/bank-connections";
import type { Account, BankAccountLink, BankConnection } from "#/types/api";
import FormDialog from "../FormDialog";
import FormSwitch from "../FormSwitch";
import FormTextField from "../FormTextField";

/** "new" makes the account from what the bank says; `everything` reads from the bank's first row. */
const schema = z
	.object({
		account_id: z.union([z.literal("new"), z.uuid()], "Choose an account"),
		everything: z.boolean(),
		since: z.string(),
	})
	.superRefine((v, ctx) => {
		if (!v.everything && !z.iso.date().safeParse(v.since).success)
			ctx.addIssue({ code: "custom", path: ["since"], message: "Choose a day" });
	});

/** Link a bank account to one of yours (same currency), or to a new one made from what the bank
 * says (its bank, number and currency): from the day chosen, or from the bank's first row, every
 * row the bank reads for it becomes a transaction by itself. A new account takes everything by
 * default, so it ends at the bank's balance; an account you already have starts today, so what
 * came before stays the review's. */
export default function LinkBankDialog({
	connection,
	link,
	accounts,
	onClose,
}: {
	connection: BankConnection;
	link: BankAccountLink;
	accounts: Account[];
	onClose: () => void;
}) {
	const { run, pending, error } = useAction();
	const sheet = useSheet(onClose);
	const bank = connection.bank.toUpperCase();
	const choices = accounts.filter((a) => a.currency === link.currency && !a.archived_at);
	const matched = choices.find((a) => a.id === link.account_id);
	// an account has this number already: linking "a new one" would take that one, so it is not
	// offered; one that can't be chosen here (archived, another currency) is said why
	const numbered = link.account_id !== null;
	const unusable = numbered && !matched ? link.account_name : null;
	// whether you set Everything yourself: until then it follows the account chosen (the form's
	// dirtiness would not do, as setting it back to its first value clears that)
	const chose = useRef(false);
	const { control, handleSubmit, setValue } = useForm<
		z.input<typeof schema>,
		unknown,
		z.output<typeof schema>
	>({
		resolver: zodResolver(schema),
		defaultValues: {
			account_id: matched?.id ?? (numbered ? "" : "new"),
			everything: !numbered,
			since: todayIso(),
		},
	});
	const everything = useWatch({ control, name: "everything" });

	async function submit(values: z.output<typeof schema>) {
		const data = {
			id: connection.id,
			number: link.number,
			account_id: values.account_id === "new" ? null : values.account_id,
			since: values.everything ? null : values.since,
		};
		if (await run(() => linkBankAccountFn({ data }))) sheet.close();
	}

	return (
		<FormDialog
			title={`Link ${bank} ${link.number}`}
			error={error}
			pending={pending}
			onSubmit={handleSubmit(submit)}
			sheet={sheet}
			maxWidth="xs"
			submitLabel="Link"
		>
			<Stack sx={{ gap: 2 }}>
				<Typography variant="body2" sx={{ color: "text.secondary" }}>
					Every row {bank} has for this account becomes a transaction by itself, with the vendor and
					category you gave the same name before, and a planned transaction is settled by its row.
					Rows before the day you choose wait for review on the Import page. An account with nothing
					in it yet starts at what {bank} says it held before its first row.
				</Typography>
				<Controller
					name="account_id"
					control={control}
					render={({ field: { ref, onChange, ...field }, fieldState }) => (
						<TextField
							{...field}
							select
							label="Maalu account"
							inputRef={ref}
							value={field.value ?? ""}
							error={Boolean(fieldState.error)}
							helperText={
								fieldState.error?.message ??
								(unusable
									? `"${unusable}" has this number but is archived or in another currency: unarchive it or give it the bank's currency to link it`
									: undefined)
							}
							onChange={(event) => {
								onChange(event);
								// a new account takes everything, one you have starts today, until you choose
								if (!chose.current) setValue("everything", event.target.value === "new");
							}}
						>
							{!numbered && (
								<MenuItem value="new">
									New account: {bank} {link.number.slice(-4)} ({link.currency})
								</MenuItem>
							)}
							{choices.map((a) => (
								<MenuItem key={a.id} value={a.id}>
									{a.name}
								</MenuItem>
							))}
						</TextField>
					)}
				/>
				<FormSwitch
					control={control}
					name="everything"
					label={`Everything ${bank} has (about a year)`}
					onChange={(on) => {
						chose.current = true;
						setValue("everything", on);
					}}
				/>
				{!everything && (
					<FormTextField
						control={control}
						name="since"
						label="From"
						type="date"
						slotProps={{ inputLabel: { shrink: true } }}
					/>
				)}
			</Stack>
		</FormDialog>
	);
}
