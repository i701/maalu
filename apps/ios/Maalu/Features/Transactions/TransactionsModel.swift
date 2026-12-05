import Foundation
import Observation
import SwiftUI

@MainActor @Observable
final class TransactionsModel {
    var filter: TransactionFilter
    private(set) var days: [TransactionDay] = []
    /// The day whose rows last passed under the top bar.
    var topDayID: TransactionDay.ID?
    var isAtTop = true
    var isTimeline = false
    var selectedDay = Calendar.current.startOfDay(for: .now)
    private(set) var loadedDay: String?
    private(set) var totals: TransactionTotals?
    /// The base currency the totals are in, learnt once, so the totals can show zeros the moment a filter is on instead of waiting for the server.
    private var totalsCurrency = ""
    /// Pairs that look like one transfer entered twice. Only for the whole list: a narrowed one has none.
    private(set) var transferSuggestions: [TransferSuggestion] = []
    private(set) var isLoading = false
    private(set) var errorMessage: String?
    private var transactions: [Transaction] = []
    private var total = 0

    private static let pageSize = 50

    init(filter: TransactionFilter = TransactionFilter()) {
        self.filter = filter
    }

    /// A list that already holds one transaction, to show its details without waiting for the page it is on.
    convenience init(showing transaction: Transaction) {
        self.init(filter: TransactionFilter(planned: transaction.planned))
        transactions = [transaction]
    }

    var isEmpty: Bool { transactions.isEmpty }

    /// The day on the timeline. Nil in the list, and while a search or filtered dates look across days.
    var shownDay: Date? {
        guard isTimeline, filter.text.trimmingCharacters(in: .whitespaces).isEmpty, filter.dateFrom == nil, filter.dateTo == nil else { return nil }
        return selectedDay
    }

    /// What is asked of the server: the filter, held to the timeline's day.
    var effectiveFilter: TransactionFilter {
        var narrowed = filter
        if let shownDay {
            narrowed.dateFrom = shownDay
            narrowed.dateTo = shownDay
        }
        return narrowed
    }

    /// The day just left stays up until the chosen one arrives, so nothing blinks out in between; not once the new one has failed to load.
    var showsLoadedDay: Bool {
        guard let shownDay, let loadedDay else { return false }
        return errorMessage == nil || ISODate.string(shownDay) == loadedDay
    }

    var timeline: [Transaction] {
        guard showsLoadedDay else { return [] }
        return TimelineDay.ordered(transactions.filter { $0.transactionDate == loadedDay })
    }

    /// The chosen day's totals; planned rows are not counted in totals.
    var dayTotals: TransactionTotals? { showsLoadedDay && !filter.planned ? totals : nil }

    /// The line under the title: the timeline's day, else the day scrolled to, else the dates filtered to, else today.
    var titleDates: String {
        if let shownDay { return TransactionDay(date: ISODate.string(shownDay), transactions: []).heading() }
        return (isAtTop ? nil : days.first { $0.id == topDayID }?.heading()) ?? filter.titleDates()
    }

    /// The totals line is for a narrowed list; planned rows are not counted in totals.
    private var showsTotals: Bool { filter.isActive && !filter.planned }

    /// What the card shows: the last totals, or zeros while the first ones are on their way, so the section is there at once and the figures roll up.
    var displayedTotals: TransactionTotals? {
        guard showsTotals else { return nil }
        if let totals { return totals }
        guard isLoading, !totalsCurrency.isEmpty else { return nil }
        return TransactionTotals(currency: totalsCurrency, income: "0", expense: "0")
    }
    var hasMore: Bool { transactions.count < total }
    /// How many rows match the filters, loaded or not.
    var matchCount: Int { total }
    var loadedIDs: [String] { transactions.map(\.id) }

    func reload(using api: Api, debounced: Bool = false) async {
        if debounced {
            try? await Task.sleep(for: .milliseconds(300))
            guard !Task.isCancelled else { return }
        }
        isLoading = true
        let asked = effectiveFilter
        let askedDay = shownDay.map(ISODate.string)
        async let pageResult: ApiResult<[Transaction]> = api.get("transactions", query: query(offset: 0))
        async let totalsResult: ApiResult<TransactionTotals>? = showsTotals || askedDay != nil ? api.get("transactions/summary", query: asked.queryItems) : nil
        async let profileResult: ApiResult<Profile>? = totalsCurrency.isEmpty ? api.get("users/me") : nil
        async let suggestionsResult: ApiResult<[TransferSuggestion]>? = asked.isActive ? nil : api.get("transactions/transfer-suggestions")
        let (result, totals, suggestions, profile) = await (pageResult, totalsResult, suggestionsResult, profileResult)
        guard !Task.isCancelled else { return }
        // one animated transaction for everything the reload changes: the figures roll, the rows fade and slide instead of jumping
        // another day on the timeline is swapped in whole: animating its rows in makes the cards flash
        withAnimation(askedDay == loadedDay ? .smooth(duration: 0.25) : nil) {
            isLoading = false
            if case .ok(let value, _) = totals { self.totals = value } else { self.totals = nil }
            if case .ok(let me, _)? = profile { totalsCurrency = me.baseCurrency }
            // a failure just means no card
            if case .ok(let value, _)? = suggestions { transferSuggestions = value } else { transferSuggestions = [] }
            if case .ok(let page, let total) = result {
                transactions = page
                self.total = total ?? page.count
                loadedDay = askedDay
            }
            finish(result)
        }
    }

    func transaction(id: String) -> Transaction? {
        transactions.first { $0.id == id }
    }

    /// Returns a message when the server refused, nil when the transaction went to the trash.
    func delete(id: String, using api: Api) async -> String? {
        let result = await api.delete("transactions/\(id)")
        if case .failed(_, let message) = result { return message }
        await reload(using: api)
        return nil
    }

    func loadMore(using api: Api) async {
        guard hasMore else { return }
        errorMessage = nil
        let result: ApiResult<[Transaction]> = await api.get("transactions", query: query(offset: transactions.count))
        guard !Task.isCancelled else { return }
        if case .ok(let page, _) = result { transactions += page }
        finish(result)
    }

    private func finish(_ result: ApiResult<[Transaction]>) {
        switch result {
        case .ok:
            errorMessage = nil
            days = TransactionDay.grouping(transactions)
        case .failed(_, let message):
            errorMessage = message
        }
    }

    private func query(offset: Int) -> [URLQueryItem] {
        // a single day comes whole: it is ordered by time here, which pages would break
        let page = shownDay != nil ? [] : [
            URLQueryItem(name: "limit", value: String(Self.pageSize)),
            URLQueryItem(name: "offset", value: String(offset)),
        ]
        return page + effectiveFilter.queryItems
    }
}
