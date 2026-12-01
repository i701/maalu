import Foundation

/// What the Dashboard was asked to show.
struct DashboardDates: Hashable {
    /// A day in the budget period to show; nil is today.
    var day: Date?
    /// Dates picked instead of a period.
    var range: Span?
}
