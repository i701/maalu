import SwiftUI

/// A limit's progress in the bar column.
struct CategoryLimitBar: View {
    let limit: CategoryLimit

    var body: some View {
        CapsuleProgress(value: Double(limit.percent) / 100)
            .tint(Color(budgetStatus: limit.status))
    }
}
