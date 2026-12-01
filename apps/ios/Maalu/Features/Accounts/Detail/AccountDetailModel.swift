import Foundation
import Observation

@MainActor @Observable
final class AccountDetailModel {
    var range = AccountHistoryRange.quarter
    var query = ""
    private(set) var points: [AccountBalancePoint] = []
    /// What came in and went out in the current budget period.
    private(set) var periodTotals: TransactionTotals?
    private(set) var period: Span?
    private(set) var periodFailed = false
    private(set) var transactions: [Transaction] = []
    private(set) var balances: [String: String] = [:]
    private(set) var baseCurrency = ""
    /// The cards on this account: its debit cards, or a credit card's own.
    private(set) var cards: [Card] = []
    /// A credit card's last statement, when it has statement days.
    private(set) var statement: CardStatement?
    private(set) var isLoading = true
    private(set) var pageFailed = false
    private var total = 0

    private static let pageSize = 30
    private static let balancesLimit = 500

    var lowest: AccountBalancePoint? { points.min { $0.value < $1.value } }
    var highest: AccountBalancePoint? { points.max { $0.value < $1.value } }
    var hasMore: Bool { transactions.count < total }

    /// The credit card this account is repaid with: the first of its cards that names an account to repay from.
    var repayingCard: Card? { cards.first { $0.kind == .credit && $0.repayAccount != nil } }

    func load(accountID: String, hasStatement: Bool = false, using api: Api, now: Date = .now) async {
        async let historyResult: ApiResult<BalanceHistory> = api.get("accounts/\(accountID)/balance-history", query: [
            URLQueryItem(name: "days", value: String(range.rawValue)),
        ])
        async let afterResult: ApiResult<[BalanceAfter]> = api.get("accounts/\(accountID)/balances-after", query: [
            URLQueryItem(name: "limit", value: String(Self.balancesLimit)),
        ])
        async let periodLoad: Void = loadPeriod(accountID: accountID, using: api, now: now)
        async let profileResult: ApiResult<Profile> = api.get("users/me")
        async let cardsResult: ApiResult<[Card]> = api.get("cards")
        let statementResult: ApiResult<CardStatement>? = hasStatement ? await api.get("accounts/\(accountID)/statement") : nil
        let (history, after, me, cards, _) = await (historyResult, afterResult, profileResult, cardsResult, periodLoad)
        if case .ok(let me, _) = me { baseCurrency = me.baseCurrency }
        guard !Task.isCancelled else { return }
        if case .ok(let value, _) = history { points = value.points }
        if case .ok(let value, _)? = statementResult { statement = value } else if !hasStatement { statement = nil }
        if case .ok(let value, _) = cards { self.cards = value.filter { $0.account.id == accountID } }
        if case .ok(let value, _) = after { balances = Dictionary(value.map { ($0.transactionId, $0.balance) }, uniquingKeysWith: { first, _ in first }) }
    }

    func loadPeriod(accountID: String, using api: Api, now: Date = .now) async {
        var shown: Span?
        if case .ok(let stats, _) = await api.periods(to: now) { shown = stats.months.last?.span }
        var totals: ApiResult<TransactionTotals>?
        if let shown {
            totals = await api.get("transactions/summary", query: [URLQueryItem(name: "account_id", value: accountID)] + shown.query)
        }
        guard !Task.isCancelled else { return }
        if case .ok(let value, _)? = totals {
            period = shown
            periodTotals = value
            periodFailed = false
        } else {
            periodFailed = true
        }
    }

    func loadTransactions(accountID: String, using api: Api, debounced: Bool = false) async {
        if debounced {
            try? await Task.sleep(for: .milliseconds(300))
            guard !Task.isCancelled else { return }
        }
        let result: ApiResult<[Transaction]> = await api.get("transactions", query: transactionsQuery(accountID: accountID, offset: 0))
        guard !Task.isCancelled else { return }
        isLoading = false
        pageFailed = false
        if case .ok(let page, let total) = result {
            transactions = page
            self.total = total ?? page.count
        }
    }

    func loadMore(accountID: String, using api: Api) async {
        guard hasMore else { return }
        pageFailed = false
        let result: ApiResult<[Transaction]> = await api.get("transactions", query: transactionsQuery(accountID: accountID, offset: transactions.count))
        guard !Task.isCancelled else { return }
        switch result {
        case .ok(let page, _): transactions += page
        case .failed: pageFailed = true
        }
    }

    /// Returns a message when the server refused, nil on success.
    func archive(_ account: Account, using api: Api) async -> String? {
        let result = await api.post("accounts/\(account.id)/\(account.isArchived ? "unarchive" : "archive")")
        if case .failed(_, let message) = result { return message }
        return nil
    }

    func delete(_ account: Account, using api: Api) async -> String? {
        let result = await api.delete("accounts/\(account.id)")
        if case .failed(_, let message) = result { return message }
        return nil
    }

    private func transactionsQuery(accountID: String, offset: Int) -> [URLQueryItem] {
        var items = [
            URLQueryItem(name: "account_id", value: accountID),
            URLQueryItem(name: "limit", value: String(Self.pageSize)),
            URLQueryItem(name: "offset", value: String(offset)),
        ]
        let text = query.trimmingCharacters(in: .whitespaces)
        if !text.isEmpty { items.append(URLQueryItem(name: "q", value: text)) }
        return items
    }

    /// Returns a message when the server refused, nil when the card is gone; its transactions keep their account.
    func deleteCard(_ card: Card, using api: Api) async -> String? {
        let result = await api.delete("cards/\(card.id)")
        if case .failed(_, let message) = result { return message }
        cards.removeAll { $0.id == card.id }
        return nil
    }
}
