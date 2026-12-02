import SwiftUI

/// A goal in the list: its name and share, an inset bar and what has been saved of the target. How much is left and what it needs a month are on the goal's own screen.
struct GoalListRow: View {
    let goal: Goal

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            AmountRow {
                Label(goal.name, systemImage: goal.reached ? "checkmark.circle.fill" : "target")
            } amount: {
                Text("\(goal.percent)%").numericFont()
            }
            .font(.app(.subheadline))
            InsetBar(value: min(Double(goal.percent) / 100, 1))
                .tint(goal.reached ? Color.green : Color.accentColor)
                .accessibilityLabel(goal.name)
                .accessibilityValue("\(goal.percent)%")
            Text("\(MoneyFormat.string(goal.saved, currency: goal.currency)) of \(MoneyFormat.string(goal.targetAmount, currency: goal.currency))")
                .font(.app(.footnote))
                .foregroundStyle(.secondary)
        }
    }
}
