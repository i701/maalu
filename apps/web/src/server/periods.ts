import { unwrap } from "#/lib/unwrap";
import { defined } from "#/lib/utils";
import type { ApiResult, MonthlyStats } from "#/types/api";
import { getMonthlyStatsFn } from "./stats";

// The API knows where the budget periods fall; with start day 1 they are calendar months.
const askFor = (to: string, months: number) =>
	getMonthlyStatsFn({ data: { months, to, periods: true } });

function periodsIn(res: ApiResult<MonthlyStats>) {
	const all = unwrap(res).months;
	return { all, current: defined(all.at(-1), "the current period") };
}

/** The last `months` budget periods ending with the one `to` is in, oldest first (`current` is the
 * newest). For a page that is nothing but those periods: a failure is the page's. */
export async function requirePeriods(to: string, months = 1) {
	return periodsIn(await askFor(to, months));
}

/** The same for a page that has more to show than its period figures: null when they cannot be
 * had. A signed-out answer still goes to sign-in. */
export async function findPeriods(to: string, months = 1) {
	const res = await askFor(to, months);
	return !res.ok && res.status !== 401 ? null : periodsIn(res);
}
