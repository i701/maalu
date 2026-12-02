import SwiftUI

/// The whole budget on one card: what is left to spend, one bar for everything spent, how many limits need a look, and how it splits by kind.
struct BudgetHeroCard: View {
    let budget: Budget
    let attention: BudgetAttention
    let kinds: [BudgetKindTotal]

    @Environment(\.colorScheme) private var scheme

    private var totals: BudgetTotals { budget.totals }
    private var available: Decimal { Money.decimal(totals.available) ?? 0 }

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            VStack(alignment: .leading, spacing: 2) {
                Text(available < 0 ? "Over the budget by" : "Left to spend")
                    .font(.app(.subheadline))
                    .foregroundStyle(.secondary)
                MoneyText(abs(available), currency: budget.currency)
                    .font(.app(.largeTitle))
                    .foregroundStyle(available < 0 ? DeltaTone.bad.ink(in: scheme) : Color.ink)
                Text("of \(MoneyFormat.string(totals.amount, currency: budget.currency)) · \(totals.percent)% used")
                    .font(.app(.footnote))
                    .foregroundStyle(.secondary)
            }
            InsetBar(value: min(Double(totals.percent) / 100, 1))
                .tint(Color(budgetStatus: totals.status))
                .accessibilityLabel("All limits")
                .accessibilityValue("\(totals.percent)%")
            if !attention.isEmpty {
                HStack(spacing: 8) {
                    if !attention.over.isEmpty {
                        DeltaChip(text: String(localized: "\(attention.over.count) over"), systemImage: "exclamationmark.triangle", tone: .bad)
                    }
                    if !attention.close.isEmpty {
                        DeltaChip(text: String(localized: "\(attention.close.count) close"), systemImage: "exclamationmark.circle", tone: .caution)
                    }
                }
            }
            if !kinds.isEmpty {
                Divider()
                BudgetKindBars(kinds: kinds)
            }
        }
        .padding(Spacing.card)
        .frame(maxWidth: .infinity, alignment: .leading)
        .card(elevation: 2)
    }
}
