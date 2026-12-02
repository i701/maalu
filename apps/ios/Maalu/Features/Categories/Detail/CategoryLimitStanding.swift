import SwiftUI

/// What is left of a period's limit or how far over it is; a shared limit is named, with its own figures.
struct CategoryLimitStanding: View {
    let limit: CategoryLimit?
    let currency: String

    var body: some View {
        if let limit {
            let activity = Money.decimal(limit.activity) ?? 0
            let left = limit.total - activity
            VStack(spacing: 2) {
                Label {
                    if left < 0 {
                        Text("\(MoneyFormat.string(-left, currency: currency)) over \(MoneyFormat.string(limit.total, currency: currency))")
                    } else {
                        Text("\(MoneyFormat.string(left, currency: currency)) left of \(MoneyFormat.string(limit.total, currency: currency))")
                    }
                } icon: {
                    Image(systemName: BudgetStatus.systemImage(limit.status))
                        .foregroundStyle(Color(historyStatus: limit.status))
                }
                if limit.isShared {
                    Text("The \(limit.name) limit, shared with other categories")
                        .font(.app(.footnote))
                        .foregroundStyle(.secondary)
                }
            }
            .font(.app(.subheadline))
            .multilineTextAlignment(.center)
        } else {
            Text("No limit this period")
                .font(.app(.subheadline))
                .foregroundStyle(.secondary)
        }
    }
}
