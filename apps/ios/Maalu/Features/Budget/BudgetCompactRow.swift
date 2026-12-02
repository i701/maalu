import SwiftUI

/// A limit on track, on one line: its name, a small bar and what is left. At large text sizes the bar goes under the name.
struct BudgetCompactRow: View {
    let item: BudgetListItem

    var body: some View {
        ViewThatFits(in: .horizontal) {
            HStack(spacing: 12) {
                Text(item.name)
                    .lineLimit(1)
                    .frame(maxWidth: .infinity, alignment: .leading)
                bar.frame(width: 80)
                left.frame(minWidth: 72, alignment: .trailing)
            }
            VStack(alignment: .leading, spacing: 6) {
                AmountRow {
                    Text(item.name)
                } amount: {
                    left
                }
                bar
            }
        }
        .font(.app(.subheadline))
    }

    private var bar: some View {
        CapsuleProgress(value: min(Double(item.percent) / 100, 1))
            .accessibilityLabel(item.name)
            .accessibilityValue("\(item.percent)%")
    }

    private var left: some View {
        Text(item.leftText)
            .foregroundStyle(.secondary)
            .lineLimit(1)
            .numericFont()
    }
}
