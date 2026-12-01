import Foundation

/// A stretch of days, both ends counted: a budget period, or a range picked on the Dashboard.
/// The API knows where the budget periods fall, so nothing here works that out.
struct Span: Hashable {
    let start: Date
    let end: Date

    /// The longest custom range, as in the web app.
    static let maxRangeDays = 400

    init(start: Date, end: Date) {
        self.start = start
        self.end = end
    }

    /// From the API's `2026-03-01` dates.
    init?(from: String?, to: String?) {
        guard let from, let to, let start = ISODate.date(from), let end = ISODate.date(to) else { return nil }
        self.init(start: start, end: end)
    }

    static func month(containing date: Date, calendar: Calendar = .current) -> Span {
        let interval = calendar.dateInterval(of: .month, for: date)
        let end = interval.flatMap { calendar.date(byAdding: .day, value: -1, to: $0.end) }
        return Span(start: interval?.start ?? date, end: end ?? date)
    }

    var isCalendarMonth: Bool {
        let month = Span.month(containing: start)
        return Calendar.current.isDate(start, inSameDayAs: month.start) && Calendar.current.isDate(end, inSameDayAs: month.end)
    }

    var days: Int {
        let calendar = Calendar.current
        let between = calendar.dateComponents([.day], from: calendar.startOfDay(for: start), to: calendar.startOfDay(for: end)).day
        return (between ?? 0) + 1
    }

    var isUsableRange: Bool { (1...Span.maxRangeDays).contains(days) }

    /// The same number of days, ending the day before this one starts.
    var before: Span { Span(start: shifted(start, by: -days), end: dayBefore) }

    var dayBefore: Date { shifted(start, by: -1) }
    var dayAfter: Date { shifted(end, by: 1) }

    func contains(_ date: Date) -> Bool {
        let calendar = Calendar.current
        let day = calendar.startOfDay(for: date)
        return day >= calendar.startOfDay(for: start) && day <= calendar.startOfDay(for: end)
    }

    /// "November 2026" for a calendar month, else "25 Dec – 24 Jan"; years are shown only when asked for.
    func label(withYear: Bool = false) -> String {
        if isCalendarMonth { return start.formatted(.dateTime.month(.wide).year()) }
        var style = Date.FormatStyle.dateTime.day().month(.abbreviated)
        if withYear { style = style.year() }
        return "\(start.formatted(style)) – \(end.formatted(style))"
    }

    /// What the dates shown are held against, in words short enough for a pill.
    func comparison(isCustom: Bool) -> String {
        if isCustom {
            return days == 1 ? String(localized: "the day before") : String(localized: "the \(days) days before")
        }
        return Calendar.current.component(.day, from: start) == 1 ? String(localized: "last month") : String(localized: "last period")
    }

    var query: [URLQueryItem] {
        [
            URLQueryItem(name: "date_from", value: ISODate.string(start)),
            URLQueryItem(name: "date_to", value: ISODate.string(end)),
        ]
    }

    private func shifted(_ date: Date, by days: Int) -> Date {
        Calendar.current.date(byAdding: .day, value: days, to: date) ?? date
    }
}
