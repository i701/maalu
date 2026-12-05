import Foundation

/// A day to pick on the timeline's strip.
struct TimelineDay: Identifiable {
    let date: Date

    var id: String { ISODate.string(date) }

    /// A year back and two months ahead, for what is planned.
    static func strip(around today: Date = .now, calendar: Calendar = .current) -> [TimelineDay] {
        let start = calendar.startOfDay(for: today)
        return (-365...60).compactMap { calendar.date(byAdding: .day, value: $0, to: start).map(TimelineDay.init) }
    }

    /// Earliest first; those without a time go last, in the order they were entered (the API sends newest first).
    static func ordered(_ transactions: [Transaction]) -> [Transaction] {
        transactions.reversed().sorted { ($0.transactionTime ?? "~") < ($1.transactionTime ?? "~") }
    }
}
