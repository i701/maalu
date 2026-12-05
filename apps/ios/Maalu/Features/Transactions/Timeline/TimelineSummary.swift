import SwiftUI

/// The day at a glance, flat on the page: what went out as the figure, what came in under it.
struct TimelineSummary: View {
    let totals: TransactionTotals

    var body: some View {
        VStack(alignment: .leading, spacing: 2) {
            Text("Spent")
                .font(.app(.subheadline))
                .foregroundStyle(Color.inkSecondary)
            MoneyText(totals.expenseValue, currency: totals.currency)
                .font(.app(.title2))
                .fontWeight(totals.expenseValue == 0 ? .quiet : .medium)
                .foregroundStyle(Color.ink)
                .lineLimit(1)
                .minimumScaleFactor(0.6)
                .contentTransition(.numericText(value: NSDecimalNumber(decimal: totals.expenseValue).doubleValue))
            if totals.incomeValue > 0 {
                DeltaChip(text: String(localized: "\(MoneyFormat.string(totals.incomeValue, currency: totals.currency, sign: .always())) in"), systemImage: "arrow.down.left", tone: .good)
                    .padding(.top, 4)
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}
