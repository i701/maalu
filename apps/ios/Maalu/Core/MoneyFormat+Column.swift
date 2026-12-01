import Foundation

extension MoneyFormat {
    /// A figure for a column whose header names the currency: no cents, and short when short numbers are on.
    static func column(_ value: Decimal, short: Bool = isShort) -> String {
        if short && abs(value) >= shortFrom {
            return value.formatted(.number.notation(.compactName).precision(.fractionLength(0...1)))
        }
        return value.formatted(.number.precision(.fractionLength(0)))
    }
}
