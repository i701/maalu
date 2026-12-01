import Foundation
import Observation

@MainActor @Observable
final class CategoryDetailModel {
    static let periodCount = 12
    static let previewCount = 8

    private(set) var periods: [CategoryPeriod] = []
    private(set) var currency = ""
    private(set) var transactions: [Transaction] = []
    private(set) var isLoading = true
    private(set) var errorMessage: String?
    /// The month picked on the chart; the last one until then.
    var selectedID: String?

    var selected: CategoryPeriod? { periods.first { $0.id == selectedID } ?? periods.last }

    func transactionFilter(categoryID: String) -> TransactionFilter {
        var filter = TransactionFilter()
        filter.categoryID = categoryID
        filter.dateFrom = selected?.span.start
        filter.dateTo = selected?.span.end
        return filter
    }

    /// The periods ending with the one `day` is in.
    func load(_ category: Category, to day: Date, using api: Api) async {
        let statsResult = await api.periods(to: day, months: Self.periodCount)
        guard case .ok(let stats, _) = statsResult, let first = stats.months.first?.span, let last = stats.months.last?.span else {
            return fail(statsResult)
        }
        async let spendingResult: ApiResult<CategoryMonths> = api.get("transactions/categories/monthly", query: Span(start: first.start, end: last.end).query + [
            URLQueryItem(name: "periods", value: "true"),
        ])
        // the API gives the budget one period at a time
        let budgets = await withTaskGroup(of: (String, Budget?).self) { group in
            for month in stats.months {
                guard let start = month.span?.start else { continue }
                group.addTask {
                    let result: ApiResult<Budget> = await api.get("budget", query: [URLQueryItem(name: "on", value: ISODate.string(start))])
                    if case .ok(let budget, _) = result { return (month.month, budget) }
                    return (month.month, nil)
                }
            }
            var byMonth: [String: Budget] = [:]
            for await (month, budget) in group { byMonth[month] = budget }
            return byMonth
        }
        let spending = await spendingResult
        guard !Task.isCancelled else { return }
        // a period whose budget is missing would read as having no limit
        guard case .ok(let data, _) = spending, budgets.count == stats.months.count else { return fail(spending) }
        currency = data.currency
        periods = CategoryPeriod.history(of: category, months: stats.months, spending: data, budgets: budgets)
        errorMessage = nil
        isLoading = false
    }

    func loadTransactions(categoryID: String, using api: Api) async {
        guard selected != nil else { return }
        transactions = []
        let query = transactionFilter(categoryID: categoryID).queryItems + [URLQueryItem(name: "limit", value: String(Self.previewCount))]
        let result: ApiResult<[Transaction]> = await api.get("transactions", query: query)
        guard !Task.isCancelled else { return }
        switch result {
        case .ok(let value, _): transactions = value
        case .failed(_, let message): errorMessage = message
        }
    }

    private func fail(_ result: ApiResult<some Any>) {
        guard !Task.isCancelled else { return }
        isLoading = false
        if case .failed(_, let message) = result {
            errorMessage = message
        } else {
            errorMessage = String(localized: "Couldn't load this category's history.")
        }
    }
}
