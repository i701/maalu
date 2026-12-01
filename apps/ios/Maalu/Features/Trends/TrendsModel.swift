import Foundation
import Observation

@MainActor @Observable
final class TrendsModel {
    var kind = TrendsKind.spending
    var months = 12
    var layout = TrendsLayout.table
    private(set) var data: CategoryMonths?
    private(set) var isLoading = true
    private(set) var errorMessage: String?

    /// The rows of the chosen kind, biggest first.
    var rows: [CategoryMonthRow] {
        (data?.categories ?? []).filter { $0.type == kind.type }.sorted { $0.totalValue > $1.totalValue }
    }

    func load(using api: Api) async {
        isLoading = true
        let result = await categoryMonths(using: api)
        guard !Task.isCancelled else { return }
        isLoading = false
        switch result {
        case .ok(let value, _):
            data = value
            errorMessage = nil
        case .failed(_, let message):
            errorMessage = message
        }
    }

    /// The columns are budget periods, so those are asked for first.
    private func categoryMonths(using api: Api) async -> ApiResult<CategoryMonths> {
        switch await api.periods(to: .now, months: months) {
        case .failed(let status, let message):
            return .failed(status: status, message: message)
        case .ok(let stats, _):
            guard let first = stats.months.first?.span, let last = stats.months.last?.span else {
                return .failed(status: 0, message: String(localized: "The server did not say which periods to show."))
            }
            return await api.get("transactions/categories/monthly", query: Span(start: first.start, end: last.end).query + [
                URLQueryItem(name: "periods", value: "true"),
            ])
        }
    }
}
