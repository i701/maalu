import { describe, expect, it } from "vitest";
import { bankBlocks, bankBrand, bankHolds, bankRowFields, readSummary } from "./banks";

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
});
