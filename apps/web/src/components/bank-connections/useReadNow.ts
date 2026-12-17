import { useRouter } from "@tanstack/react-router";
import { useState } from "react";
import { readSummary } from "#/lib/banks";
import { useAction } from "#/lib/use-action";
import { listBankConnectionsFn, readBankFn } from "#/server/bank-connections";
import type { BankConnection } from "#/types/api";
import { useNotify } from "../Notify";

const CHECK_EVERY_MS = 4000;
// A first read of a year paces through BML's 60 calls a minute: a few minutes at most.
const GIVE_UP_AFTER_CHECKS = 90;

/** What changes on the connection when a read ends, well or not (a failure that repeats the
 * last one changes only `read_ended_at`). */
const outcome = (c: BankConnection) => [c.read_ended_at, c.last_fetched_at, c.status].join("|");

/** One look at the connection: the connection, or why it could not be had. */
async function look(id: string) {
	try {
		const res = await listBankConnectionsFn();
		if (!res.ok) return res;
		const found = res.data.find((c) => c.id === id);
		return found ? { ok: true as const, data: found } : null;
	} catch {
		return { ok: false as const, status: 0, error: "Could not reach Maalu" };
	}
}

/** "Read now": the API answers at once and reads after the response, so this checks the
 * connection every few seconds until the read has ended, then refreshes the page's data. */
export function useReadNow() {
	const router = useRouter();
	const notify = useNotify();
	const action = useAction();
	const [reading, setReading] = useState(false);

	async function readNow(connection: BankConnection) {
		const bank = connection.bank.toUpperCase();
		setReading(true);
		action.setError(null);
		try {
			const started = await readBankFn({ data: { id: connection.id } }).catch(() => null);
			if (started === null) {
				action.setError("Could not reach Maalu to start the read");
				return;
			}
			if (!started.ok) {
				await action.fail(started); // a lost session goes to sign-in, anything else shows
				return;
			}
			// the connection as the read began, not as this page last loaded it: another read may
			// have ended since, with the same failure, and must not pass for this one
			const before = outcome(started.data);
			notify(`Reading ${bank}… The first read of a year takes a few minutes.`);
			const unsure = `Maalu could not check whether the ${bank} read has ended: it may still be running`;
			let told = false;
			for (let check = 0; check < GIVE_UP_AFTER_CHECKS && !told; check += 1) {
				await new Promise((done) => setTimeout(done, CHECK_EVERY_MS));
				const res = await look(connection.id);
				if (res === null) break; // removed meanwhile
				if (!res.ok) {
					if (res.status === 401) await action.fail(res); // the session ended: to sign in
					else notify(unsure);
					told = true;
				} else if (outcome(res.data) !== before) {
					notify(
						res.data.last_error
							? `${bank} could not be read: ${res.data.last_error}`
							: readSummary(bank, res.data.accounts),
					);
					told = true;
				}
			}
			if (!told) notify(unsure);
			await router.invalidate();
		} finally {
			setReading(false);
		}
	}

	return { readNow, reading, error: action.error };
}
