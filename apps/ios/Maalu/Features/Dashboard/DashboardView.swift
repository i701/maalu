import SwiftUI

struct DashboardView: View {
    @Environment(Session.self) private var session
    @State private var model = DashboardModel()
    @State private var isArranging = false
    @State private var isPickingDates = false

    var body: some View {
        @Bindable var model = model
        NavigationStack {
            CardPage {
                if model.isPartial && model.hasContent {
                    DashboardPartialRow(retry: reloadNow)
                }
                ForEach(model.blocks, id: \.[0].id) { block in
                    if block[0].isInDeck {
                        DashboardCanvas(sections: block, model: model)
                    } else {
                        DashboardSectionContent(section: block[0], model: model)
                    }
                }
            }
            // before the sheets and destinations, so the forms they open do not inherit it
            .refreshable { await load() }
            .gradientHeader(.accentLime)
            .environment(\.revealScreen, "dashboard")
            .overlay { DashboardPlaceholder(model: model, retry: reloadNow) }
            .navigationTitle(model.name.map { String(localized: "Hi, \($0)") } ?? String(localized: "Dashboard"))
            .datedTitle(model.subtitle)
            .toolbar {
                ToolbarItemGroup(placement: .primaryAction) {
                    if model.dates.range == nil {
                        PeriodSwitcher(canGoBack: model.canStepBack, canGoForward: model.canStepForward, previous: model.previousPeriod, next: model.nextPeriod)
                            .tint(.primary)
                    } else {
                        Button("Back to Periods", systemImage: "xmark", action: clearRange)
                            .tint(.primary)
                    }
                    Menu("More", systemImage: "ellipsis.circle") {
                        Button("Choose Dates", systemImage: "calendar") { isPickingDates = true }
                        Button("Arrange the dashboard", systemImage: "arrow.up.arrow.down") { isArranging = true }
                    }
                    .tint(.primary)
                }
            }
            .navigationDestination(for: DashboardRoute.self) { route in
                switch route {
                case .working:
                    if let available = model.available { AvailableWorkingView(available: available) }
                case .plan:
                    PlanView()
                case .netWorth:
                    NetWorthView()
                case .cashFlowTable(let count):
                    CashFlowTableView(months: KeptMonth.months(from: model.months.suffix(count)), currency: model.currency)
                }
            }
            .sheet(isPresented: $isArranging) {
                DashboardArrangeView(sections: model.arrangeableSections, defaults: model.shownSections, hidden: model.hidden, onSave: model.saveLayout)
            }
            .sheet(isPresented: $isPickingDates) {
                DateRangeSheet(initial: model.dates.range ?? model.period ?? .month(containing: .now), onPick: pickRange)
                    .accentTint(.accentLime)
            }
            .sheet(item: $model.openedTransaction, onDismiss: reloadNow) { transaction in
                TransactionPreviewSheet(transaction: transaction)
            }
            .sheet(isPresented: $model.isShowingTransactions, onDismiss: reloadNow) {
                TransactionsView(isSheet: true)
            }
            .task(id: model.dates) { await load() }
        }
    }

    private func load() async {
        guard let api = session.api else { return }
        await model.load(using: api)
    }

    private func pickRange(_ range: Span) {
        model.dates.range = range
    }

    private func clearRange() {
        model.dates.range = nil
    }

    private func reloadNow() {
        Task { await load() }
    }
}
