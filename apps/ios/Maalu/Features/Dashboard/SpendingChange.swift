import Foundation

/// How spending moved against what it is held against, in whole percent (negative is down).
struct SpendingChange {
    let percent: Int
    /// "last month", "last period" or "the 10 days before".
    let against: String

    /// Nil when there was nothing before to compare with.
    init?(current: Decimal, previous: Decimal?, against: String = String(localized: "last month")) {
        guard let previous, let change = PercentChange.between(current, previous) else { return nil }
        percent = Int(change.rounded())
        self.against = against
    }

    var text: String {
        if percent == 0 { return String(localized: "Same as \(against)") }
        return percent > 0 ? String(localized: "Up \(percent)% on \(against)") : String(localized: "Down \(-percent)% on \(against)")
    }

    var symbol: String {
        percent > 0 ? "arrow.up.right" : percent < 0 ? "arrow.down.right" : "equal"
    }

    /// Spending less is good news.
    var tone: DeltaTone { percent == 0 ? .neutral : percent < 0 ? .good : .bad }
}
