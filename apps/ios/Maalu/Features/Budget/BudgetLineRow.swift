import SwiftUI

struct BudgetLineRow: View {
    let line: BudgetLine
    let currency: String

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            AmountRow {
                Text(line.name)
            } amount: {
                Text("\(line.percent)%").numericFont()
            }
            if let runs = BudgetText.runs(from: line.runsFrom, until: line.runsUntil) {
                Text(runs).font(.app(.subheadline)).foregroundStyle(.secondary)
            }
            CapsuleProgress(value: min(Double(line.percent) / 100, 1))
                .tint(Color(budgetStatus: line.status))
                .accessibilityLabel(line.name)
                .accessibilityValue("\(line.percent)%")
            Text("\(MoneyFormat.string(line.activity, currency: currency)) of \(MoneyFormat.string(line.allowed, currency: currency))")
                .font(.app(.subheadline))
            BudgetStatusLabel(status: line.status, left: BudgetText.left(line.available, currency: currency))
        }
    }
}
