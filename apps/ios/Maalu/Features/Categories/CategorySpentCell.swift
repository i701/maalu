import SwiftUI

/// What a category spent, with an icon once its limit is close or over. Empty when there is neither spending nor a limit.
struct CategorySpentCell: View {
    let spent: Decimal
    /// The limit whose bar this row draws.
    let limit: CategoryLimit?
    let isLimited: Bool
    let currency: String

    var body: some View {
        HStack(spacing: 4) {
            if let limit, limit.status != "ok" {
                Image(systemName: BudgetStatus.systemImage(limit.status))
                    .font(.app(.caption))
                    .foregroundStyle(Color(budgetStatus: limit.status))
                    .accessibilityLabel(Text(BudgetStatus.title(limit.status)))
            }
            if spent != 0 {
                Text(MoneyFormat.column(spent))
                    .numericFont()
                    .lineLimit(1)
                    .minimumScaleFactor(0.7)
                    .accessibilityLabel("\(MoneyFormat.string(spent, currency: currency)) spent")
            } else if isLimited {
                Text(MoneyFormat.column(0))
                    .numericFont()
                    .foregroundStyle(.secondary)
            }
        }
    }
}
