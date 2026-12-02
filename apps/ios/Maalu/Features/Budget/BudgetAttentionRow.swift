import SwiftUI

/// A limit that is over or close to it: its name, what is left (or how far over) in the colour of its state, and its bar.
struct BudgetAttentionRow: View {
    let item: BudgetListItem
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            AmountRow {
                Text(item.name)
            } amount: {
                Text(item.leftText)
                    .foregroundStyle(item.tone.ink(in: scheme))
                    .numericFont()
            }
            InsetBar(value: min(Double(item.percent) / 100, 1))
                .tint(Color(budgetStatus: item.status))
                .accessibilityLabel(item.name)
                .accessibilityValue("\(item.percent)%")
        }
        .font(.app(.subheadline))
    }
}
