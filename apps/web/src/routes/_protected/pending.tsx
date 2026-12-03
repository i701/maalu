import Box from "@mui/material/Box";
import { createFileRoute } from "@tanstack/react-router";
import { useState } from "react";
import EmptyState from "#/components/EmptyState";
import PageHeader from "#/components/PageHeader";
import PendingOverlay from "#/components/PendingOverlay";
import ApprovalCard from "#/components/pending/ApprovalCard";
import PendingSplitCard from "#/components/pending/PendingSplitCard";
import { RouterLink } from "#/components/RouterLinks";
import SalarySplitHost from "#/components/SalarySplitHost";
import TransactionForm from "#/components/TransactionForm";
import type { FormLists } from "#/components/account/AccountTransactionList";
import { seedFromRequest } from "#/components/transaction-form/request";
import { useNotify } from "#/components/Notify";
import { splitLines, splitRequest } from "#/lib/salary";
import { unwrapOrNull } from "#/lib/unwrap";
import { loadFormLists } from "#/lib/form-lists";
import { useAction } from "#/lib/use-action";
import { approveFn, listApprovalsFn, rejectFn, reviseApprovalFn } from "#/server/approvals";
import {
	applySalarySplitFn,
	dismissSalarySplitTaskFn,
	listSalarySplitTasksFn,
} from "#/server/salary";
import type { Approval, SalarySplitTask } from "#/types/api";

export const Route = createFileRoute("/_protected/pending")({
	loader: async () => {
		// both at once; one that can't be read is said so, and the other still shown
		const [approvals, tasks] = await Promise.all([listApprovalsFn(), listSalarySplitTasksFn()]);
		return { approvals: unwrapOrNull(approvals), tasks: unwrapOrNull(tasks) };
	},
	component: PendingPage,
});

function PendingPage() {
	const loaded = Route.useLoaderData();
	const approvals = loaded.approvals ?? [];
	const tasks = loaded.tasks ?? [];
	const unread = [
		loaded.approvals ? null : "the requests from API keys",
		loaded.tasks ? null : "the salary splits",
	].filter((what): what is string => what !== null);
	const { user } = Route.useRouteContext();
	const waiting = approvals.length + tasks.length;
	const { run, pending, error, setError } = useAction();
	const notify = useNotify();
	const [reviewing, setReviewing] = useState<string | null>(null);
	// the request being edited, with what the form needs (fetched only when Edit is pressed)
	const [editing, setEditing] = useState<{ approval: Approval; lists: FormLists } | null>(null);
	const [opening, setOpening] = useState(false);

	/** Make the split as proposed: every line that can be made and has not been. */
	async function approve(task: SalarySplitTask) {
		const lines = splitLines(task.plan).filter((l) => !l.done);
		const items = splitRequest(lines);
		if (items.length === 0) return;
		if (await run(() => applySalarySplitFn({ data: { id: task.plan.salary_id, items } })))
			notify(`${task.plan.title} split`);
	}

	async function approveChange(approval: Approval) {
		if (await run(() => approveFn({ data: { id: approval.id } })))
			notify(`Approved: ${approval.title}`);
	}

	async function edit(approval: Approval) {
		setOpening(true);
		try {
			const lists = await loadFormLists(user.base_currency);
			if (lists.ok) setEditing({ approval, lists: lists.data });
			else setError(lists.error);
		} finally {
			setOpening(false);
		}
	}

	async function reject(approval: Approval) {
		if (await run(() => rejectFn({ data: { id: approval.id } })))
			notify("Rejected. Nothing changed");
	}

	async function dismiss(task: SalarySplitTask) {
		if (await run(() => dismissSalarySplitTaskFn({ data: { id: task.id } })))
			notify("Dismissed. You can still split it from the Transactions page");
	}

	return (
		<>
			<PageHeader
				title="Pending"
				symbol="task_alt"
				accent="orange"
				shape={4}
				stats={waiting > 0 ? [{ symbol: "task_alt", label: `${waiting} waiting` }] : undefined}
				description="Changes asked for with an API key, and salary splits, waiting for you to approve. Nothing changes until you say so, unless a salary rule is set to move automatically."
			/>
			<PendingOverlay>
				{unread.length > 0 && (
					<Box role="alert" sx={{ color: "error.main", mb: 2 }}>
						Could not load {unread.join(" or ")}. Reload the page to try again.
					</Box>
				)}
				{waiting === 0 && unread.length === 0 ? (
					<EmptyState firstRun symbol="task_alt" accent="orange" shape={4}>
						Nothing is waiting. What an API key (an AI agent, a script) asks to change, and the
						split of a salary when you have rules, show up here for you to approve.{" "}
						<RouterLink to="/settings">Set up your rules</RouterLink> or read{" "}
						<RouterLink to="/docs/$slug" params={{ slug: "salary-split" }}>
							how it works
						</RouterLink>
						.
					</EmptyState>
				) : (
					<Box
						component="ul"
						sx={{ listStyle: "none", m: 0, p: 0, display: "grid", gap: 2, maxWidth: 720 }}
					>
						{approvals.map((approval) => (
							<ApprovalCard
								key={approval.id}
								approval={approval}
								baseCurrency={user.base_currency}
								busy={pending || opening}
								onApprove={approveChange}
								onEdit={edit}
								onReject={reject}
							/>
						))}
						{tasks.map((task) => (
							<PendingSplitCard
								key={task.id}
								task={task}
								busy={pending}
								onApprove={approve}
								onReview={(t) => setReviewing(t.plan.salary_id)}
								onDismiss={dismiss}
							/>
						))}
					</Box>
				)}
				{error && (
					<Box role="alert" sx={{ color: "error.main", mt: 2 }}>
						{error}
					</Box>
				)}
			</PendingOverlay>
			<SalarySplitHost id={reviewing} onClose={() => setReviewing(null)} />
			{editing?.approval.preview && (
				<TransactionForm
					seed={seedFromRequest(editing.approval.preview)}
					{...editing.lists}
					revise={(body) => reviseApprovalFn({ data: { id: editing.approval.id, body } })}
					onClose={() => setEditing(null)}
				/>
			)}
		</>
	);
}
