import Foundation

/// A piece of the gauge: what one limit spent, or the smaller ones together.
struct LimitGaugeSegment: Identifiable, Equatable {
    let id: String
    let name: String
    let amount: Decimal

    static let otherID = "other"

    /// The biggest spenders, biggest first, with the rest as "Other". A limit that spent nothing (or got more back) has no piece.
    static func segments(from lines: [BudgetLine], biggest: Int = 4) -> [LimitGaugeSegment] {
        let spent = lines
            .map { LimitGaugeSegment(id: $0.id, name: $0.name, amount: Money.decimal($0.activity) ?? 0) }
            .filter { $0.amount > 0 }
            .sorted { $0.amount > $1.amount }
        // one left over keeps its own name
        guard spent.count > biggest + 1 else { return spent }
        let rest = spent.dropFirst(biggest).reduce(0) { $0 + $1.amount }
        return spent.prefix(biggest) + [LimitGaugeSegment(id: otherID, name: String(localized: "Other"), amount: rest)]
    }

    /// Where each piece starts and ends along the gauge, 0 to 1. The gauge holds `total`, or all the pieces once they pass it.
    static func spans(_ segments: [LimitGaugeSegment], total: Decimal) -> [ClosedRange<Double>] {
        let whole = max(total, segments.reduce(0) { $0 + $1.amount })
        guard whole > 0 else { return [] }
        var sum: Decimal = 0
        return segments.map { segment in
            let start = fraction(sum, of: whole)
            sum += segment.amount
            return start...fraction(sum, of: whole)
        }
    }

    /// For drawing only, so a `Double` does.
    private static func fraction(_ part: Decimal, of whole: Decimal) -> Double {
        min(NSDecimalNumber(decimal: part / whole).doubleValue, 1)
    }
}
