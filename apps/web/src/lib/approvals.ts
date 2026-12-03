import {
	ACCOUNT_GROUP_LABELS,
	type Approval,
	CARD_KIND_LABELS,
	CATEGORY_KIND_LABELS,
	INTERVAL_UNIT_LABELS,
	PAYMENT_METHOD_LABELS,
	SUBSCRIPTION_STATUS_LABELS,
	TRANSACTION_TYPE_LABELS,
} from "#/types/api";
import { formatDate, formatTime } from "./format";

const ADD = {
	expense: "Add an expense",
	income: "Add income",
	transfer: "Add a transfer",
} as const;
const POST = {
	expense: "Mark as paid",
	income: "Mark as received",
	transfer: "Mark as done",
} as const;

/** What a key asks for, as a person would say it: "Add an expense", "Mark as paid". The API's
 * title ("Create transaction") is the fallback for anything without a transaction preview. */
export function approvalHeadline(approval: Approval): string {
	const t = approval.preview;
	if (!t) return approval.title;
	if (approval.title === "Create transaction") return ADD[t.type];
	if (approval.title === "Post planned transaction") return POST[t.type];
	if (approval.title === "Update transaction") return "Change a transaction";
	return approval.title;
}

/** Whether the request can be opened in the transaction form and changed before it is approved:
 * a new transaction, which the form can draw. Not a refund: the form has no place for what it
 * refunds, so saving it would make plain income. */
export const isEditable = (approval: Approval) =>
	approval.preview != null &&
	approval.preview.refund_of == null &&
	approval.method === "POST" &&
	approval.title === "Create transaction";

/** Whether approving would also make a category, vendor or tag of this name. */
export const isNew = (
	approval: Approval,
	kind: "category" | "vendor" | "tag",
	name?: string | null,
) => name != null && approval.creates.some((c) => c.kind === kind && c.name === name);

/** The note under a preview when approving would also make things by name, so a typo is caught
 * before it becomes a category: 'Also adds the category "Junkfood" and the vendor "Ensis Mart".' */
export function createsNote(approval: Approval): string | null {
	const parts = approval.creates.map((c) => `the ${c.kind} “${c.name}”`);
	if (parts.length === 0) return null;
	const list =
		parts.length === 1 ? parts[0] : `${parts.slice(0, -1).join(", ")} and ${parts.at(-1)}`;
	return `Also adds ${list}. Check the spelling before you approve.`;
}

/** The labels the app shows for an enum, by the field it was sent in ("Payment method"). */
const VALUE_LABELS: Record<string, Record<string, string>> = {
	Type: TRANSACTION_TYPE_LABELS,
	"Payment method": PAYMENT_METHOD_LABELS,
	Kind: { ...CATEGORY_KIND_LABELS, ...CARD_KIND_LABELS },
	Group: ACCOUNT_GROUP_LABELS,
	Status: SUBSCRIPTION_STATUS_LABELS,
	"Interval unit": INTERVAL_UNIT_LABELS,
};

/** A sent value as the rest of the app writes it: "debit_card" as "Debit card", a date field's
 * "2026-12-03" as "03 Dec 2026", a time field's "13:45:00" as "13:45". Anything else, a
 * description that happens to look like a date too, is shown as it was sent. */
export function sentValue(label: string, value: string): string {
	const named = VALUE_LABELS[label]?.[value];
	if (named) return named;
	if (/\bdate$/i.test(label) && /^\d{4}-\d{2}-\d{2}$/.test(value)) return formatDate(value);
	if (/\btime$/i.test(label) && /^\d{2}:\d{2}(:\d{2})?$/.test(value))
		return formatTime(value) ?? value;
	return value;
}
