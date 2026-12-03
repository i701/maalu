import { redirect } from "@tanstack/react-router";
import type { ApiResult } from "#/types/api";

/** For route loaders: unwrap an ApiResult, sending expired sessions to /login. */
/** Like `unwrap`, but a failure other than a lost session gives null, so a page loading several
 * things can still show what it read. */
export function unwrapOrNull<T>(res: ApiResult<T>): T | null {
	if (res.ok) return res.data;
	if (res.status === 401) throw redirect({ to: "/login" });
	return null;
}

export function unwrap<T>(res: ApiResult<T>): T {
	if (res.ok) return res.data;
	if (res.status === 401) throw redirect({ to: "/login" });
	throw new Error(res.error);
}
