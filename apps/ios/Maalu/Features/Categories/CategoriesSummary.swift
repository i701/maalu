import SwiftUI

/// The top card: spending against the per-period limits (or the empty gauge without any), then everything spent and how much of it is not yet sorted into need or want.
struct CategoriesSummary: View {
    let model: CategoriesModel
    let retry: () -> Void
    let onAddLimit: () -> Void

    var body: some View {
        if model.periodFailed {
            Button("Couldn't load this period's spending. Try again", systemImage: "arrow.clockwise", action: retry)
        } else if let currency = model.currency {
            VStack(spacing: 12) {
                // without the budget there is no saying there are no limits
                let isWithoutLimits = model.budget?.lines.isEmpty == true
                if isWithoutLimits {
                    EmptyLimitGauge(spent: model.totalSpent, currency: currency, onAddLimit: model.period?.contains(.now) == true ? onAddLimit : nil)
                } else if let budget = model.budget {
                    LimitGauge(budget: budget)
                }
                VStack(spacing: 2) {
                    if !isWithoutLimits {
                        Text("\(MoneyFormat.string(model.totalSpent, currency: currency)) spent in all")
                    }
                    if let share = model.unsortedShare, share >= 0.005 {
                        Text("\(share, format: .percent.precision(.fractionLength(0))) not sorted")
                    }
                }
                .font(.app(.footnote))
                .foregroundStyle(.secondary)
            }
            .frame(maxWidth: .infinity)
            .padding(Spacing.card)
            .card()
        } else {
            LimitGaugeSkeleton()
                .frame(maxWidth: .infinity)
                .padding(Spacing.card)
                .card()
        }
    }
}
