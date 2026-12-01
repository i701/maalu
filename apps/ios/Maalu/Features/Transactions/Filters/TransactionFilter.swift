import Foundation

struct TransactionFilter: Hashable {
    var text = ""
    var type: TransactionType?
    /// Show what is coming up instead of what happened.
    var planned = false
    var dateFrom: Date?
    var dateTo: Date?
    var accountID: String?
    var categoryID: String?
    var cardID: String?
    var paymentMethod: PaymentMethod?
    var kind: NeedsWantsFilter?
    var tagIDs: Set<String> = []
    var matchesAllTags = false
    var minAmount: Decimal?
    var maxAmount: Decimal?

    /// The line under the Transactions title: the dates filtered to, or today while there are none.
    func titleDates(today: Date = .now) -> String {
        let day = Date.FormatStyle.dateTime.day().month(.abbreviated)
        switch (dateFrom, dateTo) {
        case (let from?, let to?): return Span(start: from, end: to).label()
        case (let from?, nil): return String(localized: "From \(from.formatted(day))")
        case (nil, let to?): return String(localized: "Until \(to.formatted(day))")
        case (nil, nil): return today.titleDate
        }
    }

    /// What the date pickers show: the chosen day, or today while none is chosen.
    var fromDate: Date {
        get { dateFrom ?? .now }
        set { dateFrom = newValue }
    }

    var toDate: Date {
        get { dateTo ?? .now }
        set { dateTo = newValue }
    }

    /// How many of the sheet's filters are set (the search text and the type and planned are not counted).
    var detailCount: Int {
        let dates = dateFrom != nil || dateTo != nil ? 1 : 0
        let amounts = minAmount != nil || maxAmount != nil ? 1 : 0
        return dates + amounts + [accountID, categoryID, cardID, paymentMethod?.rawValue, kind?.rawValue].compactMap { $0 }.count + (tagIDs.isEmpty ? 0 : 1)
    }

    var isActive: Bool { !text.trimmingCharacters(in: .whitespaces).isEmpty || type != nil || planned || detailCount > 0 }

    func clearingDetails() -> TransactionFilter {
        TransactionFilter(text: text, type: type, planned: planned)
    }

    var queryItems: [URLQueryItem] {
        var items: [URLQueryItem] = []
        let text = text.trimmingCharacters(in: .whitespaces)
        if !text.isEmpty { items.append(URLQueryItem(name: "q", value: text)) }
        if let type { items.append(URLQueryItem(name: "type", value: type.rawValue)) }
        if planned { items.append(URLQueryItem(name: "planned", value: "true")) }
        if let dateFrom { items.append(URLQueryItem(name: "date_from", value: ISODate.string(dateFrom))) }
        if let dateTo { items.append(URLQueryItem(name: "date_to", value: ISODate.string(dateTo))) }
        if let accountID { items.append(URLQueryItem(name: "account_id", value: accountID)) }
        if let categoryID { items.append(URLQueryItem(name: "category_id", value: categoryID)) }
        if let cardID { items.append(URLQueryItem(name: "card_id", value: cardID)) }
        if let paymentMethod { items.append(URLQueryItem(name: "payment_method", value: paymentMethod.rawValue)) }
        if let kind { items.append(URLQueryItem(name: "kind", value: kind.rawValue)) }
        if !tagIDs.isEmpty {
            items += tagIDs.sorted().map { URLQueryItem(name: "tag_id", value: $0) }
            items.append(URLQueryItem(name: "tag_match", value: matchesAllTags ? "all" : "any"))
        }
        if let minAmount { items.append(URLQueryItem(name: "min_amount", value: Money.string(minAmount))) }
        if let maxAmount { items.append(URLQueryItem(name: "max_amount", value: Money.string(maxAmount))) }
        return items
    }
}
