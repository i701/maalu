import SwiftUI

/// The picked period's spending and where it stands against its limit, over the chart of all of them.
struct CategoryHistoryCard: View {
    let model: CategoryDetailModel
    let period: CategoryPeriod

    var body: some View {
        VStack(spacing: 16) {
            VStack(spacing: 4) {
                Text(period.span.label())
                    .font(.app(.subheadline))
                    .foregroundStyle(.secondary)
                Text(MoneyFormat.string(period.spent, currency: model.currency))
                    .font(.app(.largeTitle))
                    .bold()
                    .numericFont()
                    .contentTransition(.numericText())
                    .lineLimit(1)
                    .minimumScaleFactor(0.6)
                CategoryLimitStanding(limit: period.limit, currency: model.currency)
            }
            .accessibilityElement(children: .combine)
            CategoryHistoryChart(periods: model.periods, selectedID: period.id, currency: model.currency) { model.selectedID = $0 }
        }
        .frame(maxWidth: .infinity)
        .padding(Spacing.card)
        .card()
        .animation(.snappy, value: period.id)
    }
}
