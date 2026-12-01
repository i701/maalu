import Foundation
import Observation

@MainActor @Observable
final class DashboardModel {
    var dates = DashboardDates()
    /// The days the figures below are for; nil until the server has said, or when it could not.
    private(set) var period: Span?
    /// Something failed to load, so a card may be missing.
    private(set) var isPartial = false
    /// The preview row being looked at, and whether the whole list is.
    var openedTransaction: Transaction?
    var isShowingTransactions = false
    private(set) var available: AvailableToSpend?
    private(set) var totals: TransactionTotals?
    private(set) var previousTotals: TransactionTotals?
    private(set) var categories: [CategoryTotal] = []
    private(set) var categoryMonths: CategoryMonths?
    private(set) var summary: AccountSummary?
    private(set) var months: [MonthlyPoint] = []
    private(set) var budget: Budget?
    private(set) var goals: [Goal] = []
    private(set) var latest: [Transaction] = []
    private(set) var upcoming: [Transaction] = []
    private(set) var accounts: [Account] = []
    private(set) var currency = ""
    /// What to call the person, for the greeting.
    private(set) var name: String?
    /// The order the person saved, or nil for the default one. Kept on this device, as are the cards switched off.
    private(set) var savedOrder: [String]?
    /// The cards switched off.
    private(set) var hidden: Set<DashboardSection>
    private(set) var isLoading = true
    private(set) var errorMessage: String?

    static let monthsLoaded = 12
    private static let previewCount = 5
    private static let hiddenKey = "dashboardHiddenSections"
    private static let orderKey = "dashboardSectionOrder"

    @ObservationIgnored private let defaults: UserDefaults

    init(defaults: UserDefaults = .standard) {
        self.defaults = defaults
        savedOrder = defaults.stringArray(forKey: Self.orderKey)
        hidden = Set((defaults.stringArray(forKey: Self.hiddenKey) ?? []).compactMap(DashboardSection.init(rawValue:)))
    }

    var hasContent: Bool { totals != nil || summary != nil || !months.isEmpty }
    /// Whether the budget period shown is the one today is in.
    var isCurrent: Bool { dates.range == nil && (period?.contains(.now) ?? (dates.day == nil)) }
    /// Not while another period is on its way, so a step is never taken from the one before.
    var canStepBack: Bool { dates.range == nil && period?.contains(dates.day ?? .now) == true }
    var canStepForward: Bool { canStepBack && !isCurrent && (period?.end ?? .now) < .now }
    var subtitle: String {
        if let range = dates.range { return range.label(withYear: true) }
        if let period { return period.label() }
        return isLoading ? "" : String(localized: "Period unavailable")
    }
    /// What the figures are held against, in words.
    var comparison: String { period?.comparison(isCustom: dates.range != nil) ?? String(localized: "last period") }
    var spendingRows: [SpendingRow] { SpendingRow.rows(from: categories) }
    var kindShares: [KindShare]? { KindShare.shares(from: categories) }
    var incomeRule: IncomeRule? { IncomeRule.make(from: categories) }
    var moneyFlow: MoneyFlow? { MoneyFlow.make(from: categories) }
    var creditCards: [CreditCardUsage] { CreditCardUsage.cards(from: accounts) }

    /// The cards that have something to show, in the default order. A card with nothing behind it is left out, as on the web.
    var shownSections: [DashboardSection] {
        DashboardSection.allCases.filter { section in
            switch section {
            case .available: isCurrent && available != nil
            case .metrics: totals != nil
            case .spending: !spendingRows.isEmpty
            case .spendingTrend: SpendingStack.make(from: categoryMonths ?? CategoryMonths.empty, last: Self.monthsLoaded) != nil
            case .balance: false // net worth lives on the Accounts screen; the id stays because it is the web's
            case .monthly: !months.isEmpty
            case .budget: budget?.isEmpty == false || !goals.isEmpty
            case .needsWants: kindShares != nil
            case .incomeRule: incomeRule != nil
            case .moneyFlow: moneyFlow != nil
            case .credit: !creditCards.isEmpty
            case .upcoming, .latest: true
            }
        }
    }

    /// Every card that has something to show, in the saved order, the switched-off ones too: what the arrange sheet lists.
    var arrangeableSections: [DashboardSection] {
        DashboardSection.ordered(saved: savedOrder, visible: shownSections)
    }

    var orderedSections: [DashboardSection] {
        arrangeableSections.filter { !hidden.contains($0) }
    }

    /// The cards in the saved order, with neighbouring summary cards (`isInDeck`) grouped into one flat canvas, so a summary can sit anywhere in the order.
    var blocks: [[DashboardSection]] {
        orderedSections.reduce(into: []) { blocks, section in
            if section.isInDeck, let last = blocks.last, last[0].isInDeck {
                blocks[blocks.count - 1].append(section)
            } else {
                blocks.append([section])
            }
        }
    }

    /// Saves the order (nil goes back to the default one) and which cards are switched off.
    func saveLayout(order: [DashboardSection]?, hidden: Set<DashboardSection>) {
        savedOrder = order?.map(\.rawValue)
        defaults.set(savedOrder, forKey: Self.orderKey)
        setHidden(hidden)
    }

    func setHidden(_ sections: Set<DashboardSection>) {
        hidden = sections
        defaults.set(sections.map(\.rawValue).sorted(), forKey: Self.hiddenKey)
    }

    func previousPeriod() {
        if let period, canStepBack { dates.day = period.dayBefore }
    }

    func nextPeriod() {
        if let period, canStepForward { dates.day = period.dayAfter }
    }

    func load(using api: Api, now: Date = .now) async {
        let asked = dates
        // the API knows where the budget periods fall, so the months come before what uses them
        let monthsResult = await api.periods(to: asked.range?.end ?? asked.day ?? now, months: Self.monthsLoaded)
        guard !Task.isCancelled else { return }
        let months = value(monthsResult)?.months ?? []
        let spans = months.compactMap(\.span)
        let shown = asked.range ?? spans.last
        let compared = asked.range?.before ?? spans.dropLast().last
        var trendQuery: [URLQueryItem]?
        if let first = spans.first, let last = spans.last {
            trendQuery = Span(start: first.start, end: last.end).query + [URLQueryItem(name: "periods", value: "true")]
        }

        // without the dates (the periods call failed and no range is chosen) the rest of the page still loads
        async let totalsResult: ApiResult<TransactionTotals>? = api.get("transactions/summary", ifAsked: shown?.query)
        async let previousResult: ApiResult<TransactionTotals>? = api.get("transactions/summary", ifAsked: compared?.query)
        async let categoriesResult: ApiResult<CategoryTotals>? = api.get("transactions/categories", ifAsked: shown?.query)
        async let categoryMonthsResult: ApiResult<CategoryMonths>? = api.get("transactions/categories/monthly", ifAsked: trendQuery)
        async let availableResult: ApiResult<AvailableToSpend> = api.get("stats/available-to-spend")
        async let summaryResult: ApiResult<AccountSummary> = api.get("accounts/summary")
        // budget and goals are always the current period's, whatever the rest of the page shows
        async let budgetResult: ApiResult<Budget> = api.get("budget")
        async let goalsResult: ApiResult<[Goal]> = api.get("goals")
        async let latestResult: ApiResult<[Transaction]> = api.get("transactions", query: [
            URLQueryItem(name: "limit", value: String(Self.previewCount)),
        ])
        async let upcomingResult: ApiResult<[Transaction]> = api.get("transactions", query: [
            URLQueryItem(name: "planned", value: "true"),
            URLQueryItem(name: "limit", value: String(Self.previewCount)),
        ])
        async let accountsResult: ApiResult<[Account]> = api.get("accounts")
        async let profileResult: ApiResult<Profile> = api.get("users/me")

        let (totals, previousTotals, categories, available) = await (totalsResult, previousResult, categoriesResult, availableResult)
        let (summary, budget) = await (summaryResult, budgetResult)
        let (goals, latest, upcoming, accounts) = await (goalsResult, latestResult, upcomingResult, accountsResult)
        let profile = await profileResult
        let categoryMonths = await categoryMonthsResult
        guard !Task.isCancelled else { return }
        isLoading = false

        period = shown
        self.totals = totals.flatMap(value)
        self.previousTotals = previousTotals.flatMap(value)
        self.categories = categories.flatMap(value)?.categories ?? []
        self.categoryMonths = categoryMonths.flatMap(value)
        self.available = value(available)
        self.summary = value(summary)
        self.months = months
        self.budget = value(budget)
        self.goals = value(goals) ?? []
        self.latest = value(latest) ?? []
        self.upcoming = value(upcoming) ?? []
        self.accounts = value(accounts) ?? []
        if let profile = value(profile) { name = profile.name }
        currency = self.totals?.currency ?? self.summary?.currency ?? ""
        let failures = [
            failure(monthsResult), totals.flatMap(failure), previousTotals.flatMap(failure), categories.flatMap(failure),
            categoryMonths.flatMap(failure), failure(available), failure(summary), failure(budget), failure(goals),
            failure(latest), failure(upcoming), failure(accounts),
        ].compactMap { $0 }
        isPartial = !failures.isEmpty
        errorMessage = hasContent ? nil : failures.first
    }

    private func value<T>(_ result: ApiResult<T>) -> T? {
        if case .ok(let value, _) = result { value } else { nil }
    }

    private func failure<T>(_ result: ApiResult<T>) -> String? {
        if case .failed(_, let message) = result { message } else { nil }
    }
}
