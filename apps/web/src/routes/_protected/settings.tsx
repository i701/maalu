import Card from "@mui/material/Card";
import CardContent from "@mui/material/CardContent";
import FormControlLabel from "@mui/material/FormControlLabel";
import Switch from "@mui/material/Switch";
import Stack from "@mui/material/Stack";
import { createFileRoute } from "@tanstack/react-router";
import { useNotify } from "#/components/Notify";
import PageHeader from "#/components/PageHeader";
import BackupCard from "#/components/BackupCard";
import NotificationSettings from "#/components/NotificationSettings";
import ApiKeysCard from "#/components/api-keys/ApiKeysCard";
import BankConnectionsCard from "#/components/bank-connections/BankConnectionsCard";
import NumbersCard from "#/components/NumbersCard";
import UpcomingDaysCard from "#/components/UpcomingDaysCard";
import InstallCard from "#/components/pwa/InstallCard";
import PasswordCard from "#/components/PasswordCard";
import PeriodCard from "#/components/PeriodCard";
import SessionsCard from "#/components/SessionsCard";
import TwoFactorSettings from "#/components/TwoFactorSettings";
import { unwrap } from "#/lib/unwrap";
import { useAction } from "#/lib/use-action";
import { getMeFn, updateMeFn } from "#/server/auth";
import { listAccountsFn } from "#/server/accounts";
import { getBudgetFn } from "#/server/budget";
import { listGoalsFn } from "#/server/goals";
import { listSalaryRulesFn } from "#/server/salary";
import { getScopeCatalogFn, listApiKeysFn } from "#/server/api-keys";
import { listBankConnectionsFn } from "#/server/bank-connections";
import { emailStatusFn } from "#/server/notifications";
import { listSessionsFn } from "#/server/sessions";
import SalaryRulesCard from "#/components/SalaryRulesCard";
import SwitchHint from "#/components/SwitchHint";

export const Route = createFileRoute("/_protected/settings")({
	loader: async () => {
		const [me, sessions, rules, accounts, goals, email, apiKeys, catalog, budget, banks] =
			await Promise.all([
				getMeFn(),
				listSessionsFn(),
				listSalaryRulesFn(),
				listAccountsFn(),
				listGoalsFn({ data: {} }),
				emailStatusFn(),
				listApiKeysFn(),
				getScopeCatalogFn(),
				getBudgetFn({ data: {} }),
				listBankConnectionsFn(),
			]);
		return {
			me: unwrap(me),
			sessions: unwrap(sessions),
			rules: unwrap(rules),
			accounts: unwrap(accounts),
			goals: unwrap(goals),
			email: unwrap(email),
			apiKeys: unwrap(apiKeys),
			catalog: unwrap(catalog),
			banks: unwrap(banks),
			// only for the "Your month" card: the rest of the page works without it
			budget: budget.ok ? budget.data : null,
		};
	},
	component: SettingsPage,
});

function SettingsPage() {
	const { me, sessions, rules, accounts, goals, email, apiKeys, catalog, budget, banks } =
		Route.useLoaderData();
	const { run, pending, error } = useAction();
	const notify = useNotify();

	async function setStartFromTemplate(on: boolean) {
		if (await run(() => updateMeFn({ data: { start_from_template: on } })))
			notify(on ? "Starting from a template is on" : "Starting from a template is off");
	}

	return (
		<>
			<PageHeader title="Settings" description="Choose how Maalu works for you." />
			<Stack spacing={2}>
				<Card sx={{ maxWidth: 640 }}>
					<CardContent sx={{ p: { xs: 2.5, sm: 3 } }}>
						<FormControlLabel
							control={
								<Switch
									checked={me.start_from_template}
									onChange={(_, on) => setStartFromTemplate(on)}
									disabled={pending}
								/>
							}
							label="Start from a template"
						/>
						<SwitchHint error={Boolean(error)}>
							{error ??
								"Offer your saved templates at the top of the new transaction form. Your templates are kept either way, and you can still save a transaction as a template."}
						</SwitchHint>
					</CardContent>
				</Card>
				{budget && <PeriodCard budget={budget} />}
				<SalaryRulesCard
					rules={rules}
					accounts={accounts}
					goals={goals}
					currency={me.base_currency}
				/>
				<NotificationSettings me={me} email={email} />
				<NumbersCard me={me} />
				<UpcomingDaysCard me={me} />
				<InstallCard />
				<PasswordCard twoFactor={me.two_factor_enabled} />
				<TwoFactorSettings enabled={me.two_factor_enabled} />
				<SessionsCard sessions={sessions} />
				<ApiKeysCard keys={apiKeys} catalog={catalog} />
				<BankConnectionsCard connections={banks} accounts={accounts} />
				<BackupCard />
			</Stack>
		</>
	);
}
