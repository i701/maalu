import Autocomplete, { createFilterOptions } from "@mui/material/Autocomplete";
import Box from "@mui/material/Box";
import TextField from "@mui/material/TextField";
import Typography from "@mui/material/Typography";
import { formatMoney } from "#/lib/format";
import { accountIdentity } from "#/lib/accounts";
import { ACCOUNT_GROUP_LABELS, type AccountRef } from "#/types/api";

/** An account to pick: `balance` is there for the live ones (an archived one kept for editing has
 * none), and the link for one a bank holds (`bankHolds`). */
export type AccountChoice = AccountRef & {
	balance?: string;
	linked_bank?: string | null;
	linked_since?: string | null;
};

const filter = createFilterOptions<AccountChoice>({
	stringify: (a) =>
		[a.name, ACCOUNT_GROUP_LABELS[a.group], a.currency, accountIdentity(a)]
			.filter(Boolean)
			.join(" "),
});

/** A type-to-search account picker; each option shows its balance. "" means none. */
export default function AccountPicker({
	accounts,
	exclude,
	value,
	onChange,
	label,
	required,
	error,
	helperText,
	size,
	disabled,
	blocked,
}: {
	accounts: AccountChoice[];
	/** An account to leave out (the other side of a transfer). */
	exclude?: string;
	value: string;
	onChange: (id: string) => void;
	label: string;
	required?: boolean;
	error?: boolean;
	helperText?: string;
	size?: "small" | "medium";
	disabled?: boolean;
	/** Why an account can't be picked now (a linked account's bank adds its transactions), or null. */
	blocked?: (a: AccountChoice) => string | null;
}) {
	const options = accounts.filter((a) => a.id !== exclude);
	const picked = options.find((a) => a.id === value) ?? null;
	return (
		<Autocomplete
			fullWidth
			size={size}
			disabled={disabled}
			getOptionDisabled={(a) => Boolean(blocked?.(a))}
			options={options}
			value={picked}
			onChange={(_, a) => onChange(a?.id ?? "")}
			getOptionLabel={(a) => a.name}
			isOptionEqualToValue={(a, b) => a.id === b.id}
			filterOptions={filter}
			disableClearable={required}
			noOptionsText={options.length ? "No matching account" : "No accounts to choose from"}
			renderOption={({ key, ...props }, a) => (
				<Box
					component="li"
					key={key}
					{...props}
					sx={{ display: "flex", gap: 2, alignItems: "center" }}
				>
					<Box sx={{ minWidth: 0, flex: 1 }}>
						<Typography noWrap>{a.name}</Typography>
						<Typography variant="caption" color="text.secondary" noWrap component="div">
							{blocked?.(a) ??
								[ACCOUNT_GROUP_LABELS[a.group], a.currency, accountIdentity(a)]
									.filter(Boolean)
									.join(" · ")}
						</Typography>
					</Box>
					{a.balance !== undefined && (
						<Typography
							variant="body2"
							color="text.secondary"
							sx={{ fontVariantNumeric: "tabular-nums", flexShrink: 0, ml: "auto" }}
						>
							{formatMoney(a.balance, a.currency)}
						</Typography>
					)}
				</Box>
			)}
			renderInput={(params) => (
				<TextField
					{...params}
					slotProps={{
						...params.slotProps,
						input: {
							...params.slotProps.input,
							// the balance of the chosen account, left of the clear and arrow buttons
							endAdornment: (
								<>
									{picked?.balance !== undefined && (
										<Typography
											variant="body2"
											color="text.secondary"
											sx={{ fontVariantNumeric: "tabular-nums", mr: 0.5 }}
										>
											{formatMoney(picked.balance, picked.currency)}
										</Typography>
									)}
									{params.slotProps.input.endAdornment}
								</>
							),
						},
					}}
					label={label}
					required={required}
					error={error}
					helperText={helperText}
				/>
			)}
		/>
	);
}
