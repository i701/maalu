import Foundation

/// How tall a period's bars are. With a limit the tube is the limit: the fill sits inside it and anything past it breaks out above.
/// Without one the bar is measured against the biggest period.
struct CategoryTubeHeights: Equatable {
    static let tube = 120.0
    static let fillWidth = 12.0
    /// The most that shows above a tube, however far over.
    static let headroom = 40.0

    var fill = 0.0
    var overflow = 0.0

    init(_ period: CategoryPeriod, biggest: Decimal) {
        let spent = max(period.measured, 0)
        guard spent > 0 else { return }
        // anything spent shows at least a dot
        guard let limit = period.limit else {
            fill = max(Self.share(spent, of: biggest) * Self.tube, Self.fillWidth)
            return
        }
        guard limit.total > 0 else {
            overflow = Self.headroom
            return
        }
        let share = Self.share(spent, of: limit.total)
        fill = max(min(share, 1) * Self.tube, Self.fillWidth)
        if share > 1 { overflow = min(max((share - 1) * Self.tube, Self.fillWidth), Self.headroom) }
    }

    /// For drawing only, so a `Double` does.
    private static func share(_ part: Decimal, of whole: Decimal) -> Double {
        whole > 0 ? NSDecimalNumber(decimal: part / whole).doubleValue : 0
    }
}
