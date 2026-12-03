import SwiftUI

/// A tube per period, oldest first. Tap one to read it.
struct CategoryHistoryChart: View {
    let periods: [CategoryPeriod]
    let selectedID: String?
    let currency: String
    let select: (String) -> Void

    var body: some View {
        let biggest = periods.map(\.measured).max() ?? 0
        HStack(alignment: .bottom, spacing: 0) {
            ForEach(periods) { period in
                Button {
                    select(period.id)
                } label: {
                    CategoryTube(period: period, biggest: biggest, isSelected: period.id == selectedID)
                }
                .buttonStyle(.pressable)
                .accessibilityLabel(period.span.label())
                .accessibilityValue(period.limit?.summary(currency: currency) ?? MoneyFormat.string(period.spent, currency: currency))
                .accessibilityAddTraits(period.id == selectedID ? .isSelected : [])
            }
        }
    }
}
