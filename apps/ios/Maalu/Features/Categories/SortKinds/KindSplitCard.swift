import SwiftUI

/// What the choices add up to, before they are saved: the spending split, and needs and wants against 50/30/20 of the income.
struct KindSplitCard: View {
    let totals: [CategoryTotal]
    let period: String?

    var body: some View {
        VStack(spacing: 12) {
            if let period {
                Text(period)
                    .font(.app(.footnote))
                    .foregroundStyle(.secondary)
            }
            KindSplitGauge(shares: KindShare.shares(from: totals))
            // judged against income, as the Dashboard does, never against the spending split above
            if let rule = IncomeRule.make(from: totals) {
                Divider()
                ForEach(rule.rows.filter { $0.key != .save }) { row in
                    HStack {
                        Label {
                            Text("\(Text(row.key.title)) are \(row.percent / 100, format: .percent.precision(.fractionLength(0))) of income")
                        } icon: {
                            Image(systemName: row.status.systemImage)
                                .foregroundStyle(row.status == .on ? Color.success : Color.orange)
                        }
                        Spacer()
                        Text(row.key.targetText)
                            .foregroundStyle(.secondary)
                    }
                    .font(.app(.footnote))
                    .accessibilityElement(children: .combine)
                    .accessibilityValue(Text(row.status.title))
                }
            }
        }
        .frame(maxWidth: .infinity)
        .padding(Spacing.card)
        .card()
    }
}
