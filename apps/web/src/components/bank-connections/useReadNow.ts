import { useRouter } from "@tanstack/react-router";
import { useState } from "react";
import { useAction } from "#/lib/use-action";
import { listBankConnectionsFn, readBankFn } from "#/server/bank-connections";
import type { BankConnection } from "#/types/api";
import { useNotify } from "../Notify";

const CHECK_EVERY_MS = 4000;
// A first read of a year paces through BML's 60 calls a minute: a few minutes at most.
const GIVE_UP_AFTER_CHECKS = 90;

/** What changes on the connection when a read ends, well or not. */
const outcome = (c: BankConnection) => [c.last_fetched_at, c.last_error, c.status].join("|");

/** "Read now": the API answers at once and reads after the response, so this checks the
 * connection every few seconds until the read has ended, then refreshes the page's data. */
export function useReadNow() {
	const router = useRouter();
	const notify = useNotify();
	const action = useAction();
	const [reading, setReading] = useState(false);

	async function readNow(connection: BankConnection) {
		const bank = connection.bank.toUpperCase();
		const before = outcome(connection);
		setReading(true);
		try {
			if (!(await action.run(() => readBankFn({ data: { id: connection.id } })))) return;
			notify(`Reading ${bank}… The first read of a year takes a few minutes.`);
			for (let check = 0; check < GIVE_UP_AFTER_CHECKS; check += 1) {
				await new Promise((done) => setTimeout(done, CHECK_EVERY_MS));
				const res = await listBankConnectionsFn();
				const now = res.ok ? res.data.find((c) => c.id === connection.id) : undefined;
				if (!now) break;
				if (outcome(now) === before) continue;
				const waiting = now.accounts.reduce((sum, a) => sum + a.waiting, 0);
				notify(
					now.last_error
						? `${bank} could not be read: ${now.last_error}`
						: `Read ${bank}: ${waiting} ${waiting === 1 ? "row" : "rows"} waiting for review`,
				);
				break;
			}
			await router.invalidate();
		} finally {
			setReading(false);
		}
	}

	return { readNow, reading, error: action.error };
}
