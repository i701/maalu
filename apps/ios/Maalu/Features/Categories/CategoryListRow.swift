import SwiftUI

/// A category with what it spent in the period. The row opens the category; the figure opens the transactions behind it.
struct CategoryListRow: View {
    let category: Category
    let model: CategoriesModel
    let onEdit: () -> Void
    let onShowTransactions: () -> Void

    var body: some View {
        let limit = model.limit(for: category)
        HStack {
            Button(action: onEdit) {
                VStack(alignment: .leading, spacing: 4) {
                    CategoryRow(category: category)
                    if let limit, limit.status != "ok" {
                        Label(BudgetStatus.title(limit.status), systemImage: BudgetStatus.systemImage(limit.status))
                            .font(.caption)
                            .foregroundStyle(Color(budgetStatus: limit.status))
                    }
                }
                .frame(maxWidth: .infinity, alignment: .leading)
                .contentShape(.rect)
            }
            .buttonStyle(.plain)
            if let currency = model.currency, let spend = model.spend[category.id], spend.total != 0 {
                Button(action: onShowTransactions) {
                    Text(MoneyFormat.string(spend.total, currency: currency))
                        .font(.subheadline)
                        .numericFont()
                }
                .buttonStyle(.borderless)
                .accessibilityLabel("\(MoneyFormat.string(spend.total, currency: currency)) spent. Show \(category.name) transactions")
            }
            if let limit, let currency = model.currency {
                CategoryLimitRing(limit: limit, currency: currency)
            }
        }
    }
}
