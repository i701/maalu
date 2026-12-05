/// One hour on the day's ruler, with whatever happened in it.
struct TimelineHour: Identifiable {
    let hour: Int
    var transactions: [Transaction]

    var id: Int { hour }

    /// Every hour from one after the latest timed transaction down to one before the earliest, from transactions already in `TimelineDay.ordered` order.
    static func ruler(_ transactions: [Transaction]) -> [TimelineHour] {
        let byHour = Dictionary(grouping: transactions) { hour(of: $0.transactionTime) }
        let busy = byHour.keys.compactMap { $0 }
        guard let first = busy.min(), let last = busy.max() else { return [] }
        return (max(first - 1, 0)...min(last + 1, 23)).reversed().map { TimelineHour(hour: $0, transactions: byHour[$0] ?? []) }
    }

    static func hour(of time: String?) -> Int? {
        time.flatMap { Int($0.prefix(2)) }
    }
}
