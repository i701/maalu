import { describe, expect, it } from "vitest";
import { isUsableRange, periodTitle, spanBefore, spanLabel } from "./period";

const pay = { date_from: "2026-12-25", date_to: "2027-01-24" };

describe("periods", () => {
	it("names a calendar month by name and any other span by its dates", () => {
		expect(spanLabel({ date_from: "2026-10-01", date_to: "2026-10-31" })).toBe("October 2026");
		expect(spanLabel(pay)).toBe("25 Dec – 24 Jan");
		expect(periodTitle({ month: "2027-01", ...pay })).toBe("January 2027 (25 Dec – 24 Jan)");
	});

	it("compares with the same number of days just before", () => {
		expect(spanBefore({ date_from: "2026-03-01", date_to: "2026-03-10" })).toEqual({
			date_from: "2026-02-19",
			date_to: "2026-02-28",
		});
	});

	it("refuses a backwards or too long range", () => {
		expect(isUsableRange(pay)).toBe(true);
		expect(isUsableRange({ date_from: "2026-02-02", date_to: "2026-02-01" })).toBe(false);
		expect(isUsableRange({ date_from: "2025-01-01", date_to: "2026-02-05" })).toBe(false);
	});
});
