import SwiftUI

struct BudgetView: View {
    @Environment(Session.self) private var session
    @State private var model = BudgetModel()
    @State private var addition: BudgetAddition?
    @State private var isShowingSettings = false

    var body: some View {
        NavigationStack {
            ScrollView {
                LazyVStack(spacing: 24) {
                    if let budget = model.budget {
                        if !budget.isEmpty {
                            BudgetHeroCard(budget: budget, attention: BudgetAttention(items: (budget.lines.map(BudgetListItem.init) + budget.fixedLinesInPeriod.map(BudgetListItem.init))), kinds: model.kindTotals)
                        }
                        BudgetLimitsSection(budget: budget)
                    }
                    GoalsSection(goals: model.goals)
                }
                .padding(.horizontal, Spacing.screen)
                .padding(.vertical, 8)
            }
            .overlay { BudgetPlaceholder(model: model, retry: reloadNow) }
            .gradientHeader(.accentAmber)
            .navigationTitle("Budget")
            .datedTitle(model.period?.label() ?? "")
            .toolbar {
                ToolbarItemGroup(placement: .primaryAction) {
                    PeriodSwitcher(canGoBack: model.canStep, canGoForward: model.canStep, previous: model.previousPeriod, next: model.nextPeriod)
                        .accentTint(.accentAmber)
                    Menu("Add", systemImage: "plus") {
                        Button("New Limit", systemImage: "gauge.with.needle") { addition = .limit }
                        Button("New Goal", systemImage: "target") { addition = .goal }
                    }
                    .disabled(model.budget == nil)
                    .accentTint(.accentAmber)
                }
                ToolbarItem(placement: .secondaryAction) {
                    Button("Budget Settings", systemImage: "gearshape") { isShowingSettings = true }
                        .disabled(model.budget == nil)
                        .accentTint(.accentAmber)
                }
            }
            .sheet(item: $addition) { addition in
                Group {
                    if let budget = model.budget {
                        switch addition {
                        case .limit:
                            BudgetLineFormView(budget: budget, onSaved: reloadNow)
                        case .goal:
                            GoalFormView(currency: budget.currency, onSaved: reloadNow)
                        }
                    }
                }
                .accentTint(.accentAmber)
            }
            .sheet(isPresented: $isShowingSettings) {
                Group {
                    if let budget = model.budget {
                        BudgetSettingsView(budget: budget, onSaved: reloadNow)
                    }
                }
                .accentTint(.accentAmber)
            }
            .navigationDestination(for: BudgetRoute.self) { route in
                switch route {
                case .line(let id): BudgetLineDetailView(model: model, id: id)
                case .goal(let id): GoalDetailView(model: model, id: id)
                case .fixedLine(let id): FixedBudgetLineDetailView(model: model, id: id)
                }
            }
            .refreshable { await load() }
            .task(id: model.day) { await load() }
        }
    }

    private func load() async {
        guard let api = session.api else { return }
        await model.load(using: api)
    }

    private func reloadNow() {
        Task { await load() }
    }
}
