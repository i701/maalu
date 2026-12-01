import SwiftUI

/// The top of the canvas: spending against the per-period limits, then everything spent and how much of it is not yet sorted into need or want.
struct CategoriesSummary: View {
    let model: CategoriesModel
    let retry: () -> Void

    var body: some View {
        if model.periodFailed {
            Button("Couldn't load this period's spending. Try again", systemImage: "arrow.clockwise", action: retry)
        } else if let currency = model.currency {
            VStack(spacing: 12) {
                if let budget = model.budget, !budget.lines.isEmpty {
                    LimitGauge(budget: budget)
                }
                VStack(spacing: 2) {
                    Text("\(MoneyFormat.string(model.totalSpent, currency: currency)) spent in all")
                    if let share = model.unsortedShare, share >= 0.005 {
                        Text("\(share, format: .percent.precision(.fractionLength(0))) not sorted")
                    }
                }
                .font(.footnote)
                .foregroundStyle(.secondary)
            }
            .frame(maxWidth: .infinity)
            .padding(Spacing.card)
            .card()
        }
    }
}
