import { describe, expect, it } from "vitest";
import { makeApproval, makeTransaction } from "#/test/fixtures";
import { approvalHeadline, createsNote, isEditable, isNew, sentValue } from "./approvals";

describe("approvalHeadline", () => {
	it("says what a transaction change does, as a person would", () => {
		const expense = makeTransaction({ type: "expense" });
		expect(approvalHeadline(makeApproval({ preview: expense }))).toBe("Add an expense");
		expect(
			approvalHeadline(makeApproval({ title: "Post planned transaction", preview: expense })),
		).toBe("Mark as paid");
		expect(
			approvalHeadline(
				makeApproval({
					title: "Post planned transaction",
					preview: makeTransaction({ type: "income" }),
				}),
			),
		).toBe("Mark as received");
		expect(approvalHeadline(makeApproval({ title: "Update transaction", preview: expense }))).toBe(
			"Change a transaction",
		);
	});

	it("keeps the API's title when there is no transaction to show", () => {
		expect(approvalHeadline(makeApproval({ title: "Merge category" }))).toBe("Merge category");
	});
});

describe("createsNote", () => {
	it("names everything approving would also make", () => {
		const one = makeApproval({ creates: [{ kind: "category", name: "Junkfood" }] });
		expect(createsNote(one)).toBe(
			"Also adds the category “Junkfood”. Check the spelling before you approve.",
		);
		const three = makeApproval({
			creates: [
				{ kind: "category", name: "Junkfood" },
				{ kind: "tag", name: "snacks" },
				{ kind: "vendor", name: "Ensis Mart" },
			],
		});
		expect(createsNote(three)).toBe(
			"Also adds the category “Junkfood”, the tag “snacks” and the vendor “Ensis Mart”. Check the spelling before you approve.",
		);
		expect(createsNote(makeApproval())).toBeNull();
	});

	it("tells a new name from an existing one", () => {
		const a = makeApproval({ creates: [{ kind: "vendor", name: "Ensis Mart" }] });
		expect(isNew(a, "vendor", "Ensis Mart")).toBe(true);
		expect(isNew(a, "category", "Ensis Mart")).toBe(false);
		expect(isNew(a, "vendor", null)).toBe(false);
	});
});

describe("sentValue", () => {
	it("writes a sent value as the rest of the app does", () => {
		expect(sentValue("Payment method", "debit_card")).toBe("Debit card");
		expect(sentValue("Type", "expense")).toBe("Expense");
		expect(sentValue("Transaction date", "2026-12-03")).toBe("03 Dec 2026");
		expect(sentValue("Transaction time", "13:45:00")).toBe("13:45");
	});

	it("leaves anything else as it was sent", () => {
		expect(sentValue("Description", "debit_card")).toBe("debit_card");
		expect(sentValue("Type", "something new")).toBe("something new");
		expect(sentValue("Amount", "12.50")).toBe("12.50");
		expect(sentValue("Description", "2026-12-03")).toBe("2026-12-03");
		expect(sentValue("Description", "13:45")).toBe("13:45");
		expect(sentValue("Update", "2026-12-03")).toBe("2026-12-03");
		expect(sentValue("Date", "2026-12-03")).toBe("03 Dec 2026");
	});
});

describe("isEditable", () => {
	it("offers Edit only on a new transaction the form can draw", () => {
		const preview = makeTransaction();
		expect(isEditable(makeApproval({ preview }))).toBe(true);
		expect(
			isEditable(makeApproval({ preview, title: "Update transaction", method: "PATCH" })),
		).toBe(false);
		expect(isEditable(makeApproval({ preview: null }))).toBe(false);
	});

	it("does not offer Edit on a refund, which the form would save as plain income", () => {
		const preview = makeTransaction({
			type: "income",
			refund_of: {
				id: "t0",
				amount: "40.0000",
				currency: "MVR",
				category: "Clothes",
				transaction_date: "2026-11-01",
			},
		});
		expect(isEditable(makeApproval({ preview }))).toBe(false);
	});
});
