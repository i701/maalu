import SwiftUI

struct SettingsView: View {
    @Environment(Session.self) private var session
    @State private var model = SettingsModel()
    @State private var isChangingPeriod = false

    var body: some View {
        @Bindable var model = model
        SurfaceList {
            if let message = model.errorMessage {
                Text(message).foregroundStyle(.red)
            }
            if let settings = model.settings {
                Section {
                    LabeledContent("Email", value: settings.email)
                }
                ShortNumbersSection()
                TransactionsLayoutSection()
                if let budget = model.budget {
                    YourMonthSection(startDay: budget.periodStartDay) { isChangingPeriod = true }
                }
                Section {
                    Toggle("Start from a template", isOn: flag("start_from_template", settings.startFromTemplate) { $0.startFromTemplate = $1 })
                    Picker("Default account", selection: defaultAccount(settings)) {
                        Text("None").tag(String?.none)
                        ForEach(model.accounts) { Text($0.name).tag(String?.some($0.id)) }
                    }
                } header: {
                    Text("New transactions")
                } footer: {
                    Text("Offer your saved templates when adding a transaction. A new transaction starts in the default account.")
                }
                Section {
                    NavigationLink("When my salary arrives", value: SettingsRoute.salaryRules)
                }
                Section {
                    Toggle("Payments", isOn: flag("notify_payments", settings.notifyPayments) { $0.notifyPayments = $1 })
                    Toggle("Budget", isOn: flag("notify_budget", settings.notifyBudget) { $0.notifyBudget = $1 })
                    Toggle("Goals", isOn: flag("notify_goals", settings.notifyGoals) { $0.notifyGoals = $1 })
                    if model.canEmail {
                        Toggle("Email me", isOn: flag("notify_email", settings.notifyEmail) { $0.notifyEmail = $1 })
                        Toggle("Sign-in alerts", isOn: flag("notify_login", settings.notifyLogin) { $0.notifyLogin = $1 })
                        Button(model.isSendingTest ? "Sending…" : "Send a test email", action: sendTestEmail)
                            .disabled(model.isSendingTest)
                    }
                } header: {
                    Text("Notifications")
                } footer: {
                    Text(model.canEmail ? "Email goes to \(settings.email)." : "Email is not set up on this server.")
                }
                Section("Security") {
                    NavigationLink("Change password", value: SettingsRoute.password)
                    NavigationLink("Two-factor sign-in", value: SettingsRoute.twoFactor)
                    NavigationLink("Where you are signed in", value: SettingsRoute.sessions)
                }
            }
        }
        .overlay { if model.settings == nil && model.errorMessage == nil { ProgressView() } }
        .gradientHeader(.brand)
        .navigationTitle("Settings")
        .navigationBarTitleDisplayMode(.inline)
        .navigationDestination(for: SettingsRoute.self) { route in
            switch route {
            case .password: ChangePasswordView(twoFactor: model.settings?.twoFactorEnabled ?? false)
            case .twoFactor: TwoFactorView(enabled: model.settings?.twoFactorEnabled ?? false) { await load() }
            case .sessions: SessionsView()
            case .salaryRules: SalaryRulesView()
            }
        }
        .sheet(isPresented: $isChangingPeriod) {
            if let budget = model.budget {
                BudgetSettingsView(budget: budget, onSaved: reloadNow)
            }
        }
        .alert("Test email", item: $model.testEmailMessage) { _ in
        } message: { message in
            Text(message)
        }
        .refreshable { await load() }
        .task { await load() }
    }

    private func flag(_ key: String, _ value: Bool, change: @escaping (inout UserSettings, Bool) -> Void) -> Binding<Bool> {
        Binding(get: { value }, set: { on in save(key, on) { change(&$0, on) } })
    }

    private func defaultAccount(_ settings: UserSettings) -> Binding<String?> {
        Binding(get: { settings.defaultAccountId }, set: { id in save("default_account_id", id) { $0.defaultAccountId = id } })
    }

    private func save<Value: Encodable & Sendable>(_ key: String, _ value: Value, change: @escaping (inout UserSettings) -> Void) {
        Task {
            guard let api = session.api else { return }
            await model.save(key, value, change: change, using: api)
        }
    }

    private func sendTestEmail() {
        Task {
            guard let api = session.api else { return }
            await model.sendTestEmail(using: api)
        }
    }

    private func reloadNow() {
        Task { await load() }
    }

    private func load() async {
        guard let api = session.api else { return }
        await model.load(using: api)
    }
}
