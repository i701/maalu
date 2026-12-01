import Foundation

struct MonthlyPoint: Decodable, Identifiable {
    let month: String
    let income: String
    let expense: String
    /// The days counted: a budget period, or the calendar month.
    var dateFrom: String?
    var dateTo: String?

    var id: String { month }

    var start: Date? { ISODate.date(month + "-01") }
    var incomeValue: Decimal { Money.decimal(income) ?? 0 }
    var expenseValue: Decimal { Money.decimal(expense) ?? 0 }

    /// Income less spending; refunds are already taken off spending, so a month can keep more than it earned.
    var kept: Decimal { incomeValue - expenseValue }

    /// A server too old to say which days it counted counts calendar months.
    var span: Span? {
        Span(from: dateFrom, to: dateTo) ?? start.map { Span.month(containing: $0) }
    }

    /// "January 2027", with the days when it is not the calendar month.
    var title: String {
        let name = start?.formatted(.dateTime.month(.wide).year()) ?? month
        guard let span, !span.isCalendarMonth else { return name }
        return "\(name) (\(span.label()))"
    }
}
