import Foundation
import Observation

@MainActor @Observable
final class CategoriesModel {
    private(set) var categories: [Category] = []
    private(set) var isLoading = true
    private(set) var errorMessage: String?
    var search = ""
    /// A day in the budget period to show; nil is today.
    var day: Date?
    private(set) var period: Span?
    private(set) var periodFailed = false
    private(set) var totals: CategoryTotals?
    private(set) var budget: Budget?

    var currency: String? { totals?.currency }
    var spend: [String: CategorySpend] { CategorySpend.byCategory(totals?.categories ?? []) }
    /// Everything spent in the period, each category counted once.
    var totalSpent: Decimal { (totals?.categories ?? []).filter(\.isExpense).reduce(0) { $0 + $1.value } }
    var unsortedShare: Double? { KindShare.shares(from: totals?.categories ?? [])?.first { $0.kind == .unsorted }?.share }
    /// Not while another period is on its way, so a step is never taken from the one before.
    var canStepBack: Bool { period?.contains(day ?? .now) == true }
    var canStepForward: Bool { canStepBack && period?.contains(.now) == false && (period?.end ?? .now) < .now }

    func limit(for category: Category) -> CategoryLimit? {
        budget.flatMap { CategoryLimit.covering(category.id, parent: category.parentId, in: $0) }
    }

    /// The filters behind a category's figure; the API counts a parent's sub-categories in.
    func transactionFilter(for category: Category) -> TransactionFilter {
        var filter = TransactionFilter()
        filter.categoryID = category.id
        filter.dateFrom = period?.start
        filter.dateTo = period?.end
        return filter
    }

    func previousPeriod() {
        if let period, canStepBack { day = period.dayBefore }
    }

    func nextPeriod() {
        if let period, canStepForward { day = period.dayAfter }
    }

    /// The money is an extra: the categories work without it.
    func loadPeriod(using api: Api, now: Date = .now) async {
        var shown: Span?
        if case .ok(let stats, _) = await api.periods(to: day ?? now) { shown = stats.months.last?.span }
        var totals: CategoryTotals?
        var budget: Budget?
        if let shown {
            async let totalsResult: ApiResult<CategoryTotals> = api.get("transactions/categories", query: shown.query)
            // asked for by the period's own day, so the limits are for the period on screen
            async let budgetResult: ApiResult<Budget> = api.get("budget", query: [URLQueryItem(name: "on", value: ISODate.string(shown.start))])
            let results = await (totalsResult, budgetResult)
            if case .ok(let value, _) = results.0 { totals = value }
            if case .ok(let value, _) = results.1 { budget = value }
        }
        guard !Task.isCancelled else { return }
        period = shown
        self.totals = totals
        self.budget = budget
        periodFailed = totals == nil
    }

    /// What the search leaves; the list is small, so it is done here.
    var visible: [Category] {
        let typed = search.trimmingCharacters(in: .whitespaces)
        guard !typed.isEmpty else { return categories }
        return categories.filter { $0.path.localizedStandardContains(typed) }
    }

    var unsortedCount: Int { categories.filter { $0.effectiveKind == nil }.count }

    func load(using api: Api) async {
        let result: ApiResult<[Category]> = await api.get("categories")
        guard !Task.isCancelled else { return }
        isLoading = false
        switch result {
        case .ok(let value, _):
            categories = value
            errorMessage = nil
        case .failed(_, let message):
            errorMessage = message
        }
    }

    /// Returns a message when the server refused (for example "in use"), nil on success.
    func delete(_ category: Category, using api: Api) async -> String? {
        let result = await api.delete("categories/\(category.id)")
        if case .failed(_, let message) = result { return message }
        await load(using: api)
        await loadPeriod(using: api)
        return nil
    }

    /// Returns a message when the server refused, nil on success.
    func merge(_ category: Category, into target: Category, using api: Api) async -> String? {
        let result: ApiResult<Category> = await api.postJSON("categories/\(category.id)/merge", body: MergeRequest(intoId: target.id))
        if case .failed(_, let message) = result { return message }
        await load(using: api)
        await loadPeriod(using: api)
        return nil
    }

    /// Sets each group of changes at once. Returns a message when the server refused, nil on success.
    func setKinds(_ changes: [(ids: [String], kind: CategoryKind?)], using api: Api) async -> String? {
        for change in changes where !change.ids.isEmpty {
            let result: ApiResult<CategoryKindResult> = await api.patchJSON("categories/kind", body: CategoryKindRequest(ids: change.ids, kind: change.kind))
            if case .failed(_, let message) = result { return message }
        }
        await load(using: api)
        return nil
    }
}
