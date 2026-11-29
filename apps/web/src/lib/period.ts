import { monthBounds, monthLabel } from "./dashboard";

export type Span = { date_from: string; date_to: string };

/** The longest custom range: what the net worth line can draw. */
export const MAX_RANGE_DAYS = 400;

const DAY = 86_400_000;

export function addDays(on: string, days: number): string {
	return new Date(Date.parse(on) + days * DAY).toISOString().slice(0, 10);
}

const dayCount = ({ date_from, date_to }: Span) =>
	(Date.parse(date_to) - Date.parse(date_from)) / DAY + 1;

export function isUsableRange(span: Span): boolean {
	const days = dayCount(span);
	return days >= 1 && days <= MAX_RANGE_DAYS;
}

/** The same number of days, ending the day before `span` starts. */
export function spanBefore(span: Span): Span {
	return {
		date_from: addDays(span.date_from, -dayCount(span)),
		date_to: addDays(span.date_from, -1),
	};
}

const shortDay = (on: string, withYear: boolean) =>
	new Date(on).toLocaleDateString("en-GB", {
		day: "numeric",
		month: "short",
		...(withYear ? { year: "numeric" } : {}),
		timeZone: "UTC",
	});

const isCalendarMonth = ({ date_from, date_to }: Span) => {
	const month = monthBounds(date_from);
	return month.start === date_from && month.end === date_to;
};

/** "October 2026" for a calendar month, otherwise the dates: "25 Dec – 24 Jan". Years are shown
 * only when asked for. */
export function spanLabel(span: Span, withYear = false): string {
	if (isCalendarMonth(span)) return monthLabel(span.date_from);
	return `${shortDay(span.date_from, withYear)} – ${shortDay(span.date_to, withYear)}`;
}

/** A chart column's full name: "January 2027", with the dates when it is not the calendar month. */
export function periodTitle(period: Span & { month: string }): string {
	const name = monthLabel(`${period.month}-01`);
	return isCalendarMonth(period) ? name : `${name} (${spanLabel(period)})`;
}
