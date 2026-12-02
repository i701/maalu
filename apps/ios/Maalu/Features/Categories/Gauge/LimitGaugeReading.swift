import SwiftUI

/// The middle of the gauge: what is left of the limits or how far over they are, or the piece being held.
struct LimitGaugeReading: View {
    let held: LimitGaugeSegment?
    let left: Decimal
    let limit: Decimal
    let currency: String
    /// False until the gauge sweeps in, so the figure rolls up from zero with it.
    var isShown = true

    private var isOver: Bool { held == nil && left < 0 }

    var body: some View {
        let amount = held?.amount ?? abs(left)
        let shown = isShown ? amount : 0
        VStack(spacing: 0) {
            HStack(spacing: 6) {
                if isOver {
                    Image(systemName: BudgetStatus.systemImage("over"))
                        .font(.app(.title3))
                }
                Text(MoneyFormat.column(shown))
                    .font(.app(.largeTitle))
                    .bold()
                    .numericFont()
                    .contentTransition(.numericText(value: NSDecimalNumber(decimal: shown).doubleValue))
            }
            .foregroundStyle(isOver ? Color.red : Color.primary)
            Group {
                if let held {
                    Text(held.name)
                } else if isOver {
                    Text("\(currency) over \(MoneyFormat.column(limit))")
                } else {
                    Text("\(currency) left of \(MoneyFormat.column(limit))")
                }
            }
            .font(.app(.footnote))
            .foregroundStyle(.secondary)
        }
        .lineLimit(1)
        .minimumScaleFactor(0.5)
        .accessibilityElement(children: .combine)
    }
}
