import bmlLogo from "#/assets/banks/bml.svg";
import mibLogo from "#/assets/banks/mib.svg";
import type { BankAccountLink, BankLedgerSummary, Transaction } from "#/types/api";
import { formatMoney } from "./format";

/** A bank the app knows the look of: its logo and its colour (the chip's tint). */
export type BankBrand = { logo: string; accent: string };

// The colours are the banks' own, the logos the same files the iOS app uses.
const BRANDS: Record<string, BankBrand> = {
	mib: { logo: mibLogo, accent: "#006A4D" },
	bml: { logo: bmlLogo, accent: "#E21B23" },
};

/** The brand of a bank by the name typed on the account (any case, spaces around ignored), or
 * null for any other bank, which gets a plain grey chip. */
export function bankBrand(bank: string | null | undefined): BankBrand | null {
	return BRANDS[bank?.trim().toLowerCase() ?? ""] ?? null;
}

/** A bank row's fields (what the bank sent, kept in the ledger) as name and text, in the bank's
 * order, leaving out the empty ones. */
export function bankRowFields(raw: Record<string, unknown>): { name: string; text: string }[] {
	return Object.entries(raw).flatMap(([name, value]) => {
		if (value === null || value === undefined || value === "") return [];
		return [{ name, text: typeof value === "string" ? value : JSON.stringify(value) }];
	});
}

/** What decides whether a bank holds an account's transactions: the bank it is linked to, if any,
 * and the day from which (null: from the start). */
export type BankLink = { linked_bank?: string | null; linked_since?: string | null };

/** Whether an account's transactions on `day` (ISO) come from its linked bank, as the API decides
 * (`Account.bank_holds`): from its link day, or always when linked from the start. Only the bank
 * adds them there; by hand only a planned one can go in. */
export function bankHolds(account: BankLink, day: string): boolean {
	return Boolean(account.linked_bank) && (!account.linked_since || day >= account.linked_since);
}

/** Why an account can't take a transaction added by hand on `day`, or null when it can. */
export function bankBlocks(account: BankLink, day: string, planned: boolean): string | null {
	if (planned || !bankHolds(account, day)) return null;
	return `From ${(account.linked_bank ?? "the bank").toUpperCase()}: switch on Planned to add it`;
}

const rowCount = (n: number) => `${n} ${n === 1 ? "row" : "rows"}`;

/** What a read of a bank left, in a sentence or three: linked accounts are up to date (their rows
 * came in by themselves), rows of accounts in Maalu wait for review on the Import page (a linked
 * account's too: from before its link day, or perhaps entered by hand already), and rows of bank
 * accounts not in Maalu yet wait until they are linked. */
export function readSummary(
	bank: string,
	accounts: Pick<BankAccountLink, "account_name" | "linked" | "waiting" | "can_fetch">[],
): string {
	const read = accounts.filter((a) => a.can_fetch);
	const linked = read
		.filter((a) => a.linked && a.waiting === 0)
		.map((a) => a.account_name ?? "an account");
	const review = read.filter((a) => a.account_name && (!a.linked || a.waiting > 0));
	const unknown = read.filter((a) => !a.account_name && a.waiting > 0);
	const parts: string[] = [];
	if (linked.length)
		parts.push(`${linked.join(", ")} ${linked.length === 1 ? "is" : "are"} up to date`);
	const waiting = review.reduce((sum, a) => sum + a.waiting, 0);
	if (waiting)
		parts.push(
			`${rowCount(waiting)} ${waiting === 1 ? "waits" : "wait"} for review on the Import page`,
		);
	const elsewhere = unknown.reduce((sum, a) => sum + a.waiting, 0);
	if (elsewhere) {
		const where = unknown.length === 1 ? "a bank account" : `${unknown.length} bank accounts`;
		parts.push(
			`${rowCount(elsewhere)} ${elsewhere === 1 ? "is" : "are"} in ${where} not in Maalu yet: link ${unknown.length === 1 ? "it" : "them"} in Settings to bring ${elsewhere === 1 ? "it" : "them"} in`,
		);
	}
	return `Read ${bank}: ${parts.length ? parts.join(". ") : "nothing new"}.`;
}

/** How an account's balance stands against its bank's, and what of the bank's rows explains a
 * difference, in a line: "Matches BML · 1 not settled by BML yet" or "MVR 520.00 more than BML:
 * 2 rows waiting (−MVR 520.00), 1 left out". */
export function bankGapText(summary: BankLedgerSummary, currency: string): string {
	const bank = summary.bank.toUpperCase();
	const reasons: string[] = [];
	if (summary.waiting)
		reasons.push(
			`${rowCount(summary.waiting)} waiting (${formatMoney(summary.waiting_amount, currency)})`,
		);
	if (summary.left_out) reasons.push(`${summary.left_out} left out`);
	if (summary.not_settled) reasons.push(`${summary.not_settled} not settled by ${bank} yet`);
	if (Number(summary.held) > 0) reasons.push(`${formatMoney(summary.held, currency)} held`);
	const why = reasons.length ? `: ${reasons.join(", ")}` : "";
	if (summary.difference === null) return `${bank} gave no balance${why}`;
	const gap = Number(summary.difference);
	// matching, the rest is only so: nothing to explain
	if (gap === 0) return [`Matches ${bank}`, ...reasons].join(" · ");
	const size = formatMoney(String(Math.abs(gap)), currency);
	return `${size} ${gap > 0 ? "less" : "more"} than ${bank}${why}`;
}

/** What the transaction form locks on a transaction from a linked account's bank (the API
 * refuses changing them): the amount, account, day and Planned (`fields`), and the time when the
 * bank gave it (`time`, from `bank_time`: a purchase has none, so a time added to it stays yours
 * to change or clear). A transfer's two accounts stay open, as one side may be yours. */
export function bankLock(transaction?: Pick<Transaction, "bank_held" | "bank_time">) {
	const fields = transaction?.bank_held === true;
	return { fields, time: fields && transaction.bank_time };
}

/** The account a new transaction starts in: the default one, unless a linked account's bank holds
 * it on `day` (a transaction could not be saved there by hand as it starts). */
export function usableDefault<A extends { id: string } & BankLink>(
	accounts: A[],
	defaultId: string | null | undefined,
	day: string,
): A | undefined {
	return accounts.find((a) => a.id === defaultId && !bankHolds(a, day));
}
