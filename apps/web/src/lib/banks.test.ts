import { describe, expect, it } from "vitest";
import {
	bankBlocks,
	bankBrand,
	bankGapText,
	bankHolds,
	bankLock,
	bankRowFields,
	readSummary,
	usableDefault,
} from "./banks";

describe("bankBrand", () => {
	it("knows MIB and BML whatever the case or spacing", () => {
		expect(bankBrand("MIB")?.accent).toBe("#006A4D");
		expect(bankBrand(" bml ")?.accent).toBe("#E21B23");
		expect(bankBrand("Bml")?.logo).toBe(bankBrand("BML")?.logo);
	});

	it("gives MIB and BML their own logos", () => {
		expect(bankBrand("MIB")?.logo).not.toBe(bankBrand("BML")?.logo);
	});

	it("has no brand for any other bank, or none", () => {
		expect(bankBrand("SBI")).toBeNull();
		expect(bankBrand("")).toBeNull();
		expect(bankBrand(null)).toBeNull();
		expect(bankBrand(undefined)).toBeNull();
	});
});

describe("bankRowFields", () => {
	it("keeps the bank's order and leaves out empty fields", () => {
		const raw = {
			description: "Transfer Debit",
			narrative1: "",
			narrative4: null,
			amount: -50,
			minus: true,
		};
		expect(bankRowFields(raw)).toEqual([
			{ name: "description", text: "Transfer Debit" },
			{ name: "amount", text: "-50" },
			{ name: "minus", text: "true" },
		]);
	});
});

describe("bankHolds and bankBlocks", () => {
	const linked = { linked_bank: "bml", linked_since: "2026-12-06" };
	it("holds a linked account's days from its link day", () => {
		expect(bankHolds(linked, "2026-12-06")).toBe(true);
		expect(bankHolds(linked, "2026-12-05")).toBe(false);
		expect(bankHolds({ linked_bank: "bml", linked_since: null }, "2020-01-01")).toBe(true);
		expect(bankHolds({ linked_bank: null, linked_since: null }, "2026-12-06")).toBe(false);
		expect(bankHolds({}, "2026-12-06")).toBe(false);
	});

	it("blocks adding by hand there, unless it is planned", () => {
		expect(bankBlocks(linked, "2026-12-16", false)).toBe("From BML: switch on Planned to add it");
		expect(bankBlocks(linked, "2026-12-16", true)).toBeNull();
		expect(bankBlocks(linked, "2026-12-01", false)).toBeNull();
	});
});

const bankAccount = (
	o: Partial<{ account_name: string | null; linked: boolean; waiting: number; can_fetch: boolean }>,
) => ({ account_name: null, linked: false, waiting: 0, can_fetch: true, ...o });

describe("readSummary", () => {
	it("says linked accounts are up to date and where the waiting rows are", () => {
		const text = readSummary("BML", [
			bankAccount({ account_name: "BML 0629", linked: true }),
			bankAccount({ waiting: 11 }),
			bankAccount({ waiting: 7 }),
			bankAccount({ can_fetch: false, waiting: 3 }), // a card: not read
		]);
		expect(text).toBe(
			"Read BML: BML 0629 is up to date. 18 rows are in 2 bank accounts not in Maalu yet: link them in Settings to bring them in.",
		);
	});

	it("points rows of an account in Maalu to the Import page", () => {
		expect(readSummary("BML", [bankAccount({ account_name: "Savings", waiting: 1 })])).toBe(
			"Read BML: 1 row waits for review on the Import page.",
		);
		expect(readSummary("BML", [bankAccount({ account_name: "Savings" })])).toBe(
			"Read BML: nothing new.",
		);
	});

	it("does not call a linked account with rows waiting up to date", () => {
		const linked = bankAccount({ account_name: "BML 0629", linked: true, waiting: 2 });
		expect(readSummary("BML", [linked])).toBe(
			"Read BML: 2 rows wait for review on the Import page.",
		);
	});
});

const ledgerSummary = (o: Partial<Parameters<typeof bankGapText>[0]> = {}) => ({
	bank: "bml",
	number: "7770000010629",
	linked: true,
	read_at: null,
	bank_balance: "405",
	maalu_balance: "925",
	difference: "-520",
	waiting: 2,
	waiting_amount: "-520",
	left_out: 0,
	not_settled: 0,
	held: "0",
	...o,
});

describe("bankGapText", () => {
	it("says the balance matches, or by how much it differs and why", () => {
		expect(bankGapText(ledgerSummary({ difference: "0", waiting: 0 }), "MVR")).toBe("Matches BML");
		expect(bankGapText(ledgerSummary({ difference: "0", waiting: 0, not_settled: 1 }), "MVR")).toBe(
			"Matches BML · 1 not settled by BML yet",
		);
		const text = bankGapText(ledgerSummary(), "MVR");
		expect(text).toMatch(/^MVR\s?520\.00 more than BML: 2 rows waiting \(/);
		expect(bankGapText(ledgerSummary({ difference: null, waiting: 0 }), "MVR")).toBe(
			"BML gave no balance",
		);
	});
});

describe("bankLock and usableDefault", () => {
	it("locks a bank row's fields, and its time only when the bank gave one", () => {
		expect(bankLock({ bank_held: true, bank_time: true })).toEqual({ fields: true, time: true });
		// a purchase: no time from the bank, so one added to it stays open
		expect(bankLock({ bank_held: true, bank_time: false })).toEqual({
			fields: true,
			time: false,
		});
		expect(bankLock({ bank_held: false, bank_time: true })).toEqual({
			fields: false,
			time: false,
		});
		expect(bankLock(undefined)).toEqual({ fields: false, time: false });
	});

	it("does not start a new transaction in an account the bank holds today", () => {
		const accounts = [
			{ id: "a", linked_bank: "bml", linked_since: null },
			{ id: "b", linked_bank: null, linked_since: null },
		];
		expect(usableDefault(accounts, "a", "2026-12-17")).toBeUndefined();
		expect(usableDefault(accounts, "b", "2026-12-17")?.id).toBe("b");
		expect(usableDefault(accounts, null, "2026-12-17")).toBeUndefined();
	});
});
