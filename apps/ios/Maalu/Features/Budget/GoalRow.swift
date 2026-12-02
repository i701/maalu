import SwiftUI

struct GoalRow: View {
    let goal: Goal

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            AmountRow {
                Label(goal.name, systemImage: goal.reached ? "checkmark.circle.fill" : "target")
            } amount: {
                Text("\(goal.percent)%").numericFont()
            }
            CapsuleProgress(value: min(Double(goal.percent) / 100, 1))
                .tint(goal.reached ? Color.green : Color.accentColor)
                .accessibilityLabel(goal.name)
                .accessibilityValue("\(goal.percent)%")
            Text("\(MoneyFormat.string(goal.saved, currency: goal.currency)) of \(MoneyFormat.string(goal.targetAmount, currency: goal.currency))")
                .font(.app(.subheadline))
            Text(goal.reached ? String(localized: "Done") : String(localized: "\(MoneyFormat.string(goal.remaining, currency: goal.currency)) to go"))
                .font(.app(.subheadline))
                .foregroundStyle(.secondary)
            if let need = BudgetText.need(of: goal) {
                Text(need).font(.app(.subheadline)).foregroundStyle(.secondary)
            }
        }
    }
}
