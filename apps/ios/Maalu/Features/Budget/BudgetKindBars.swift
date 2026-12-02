import SwiftUI

/// Needs, wants and the rest as thin bars side by side, each with the share of its limits spent.
struct BudgetKindBars: View {
    let kinds: [BudgetKindTotal]

    var body: some View {
        HStack(alignment: .top, spacing: 16) {
            ForEach(kinds) { kind in
                VStack(alignment: .leading, spacing: 6) {
                    HStack {
                        Text(kind.title)
                        Spacer()
                        Text(kind.share, format: .percent.precision(.fractionLength(0)))
                            .numericFont()
                    }
                    .font(.app(.footnote))
                    .foregroundStyle(.secondary)
                    CapsuleProgress(value: min(kind.share, 1))
                        .accessibilityLabel(Text(kind.title))
                        .accessibilityValue(Text(kind.share, format: .percent.precision(.fractionLength(0))))
                }
            }
        }
    }
}
