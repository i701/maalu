import SwiftUI

/// A limit's progress in the bar column.
struct CategoryLimitBar: View {
    let limit: CategoryLimit
    @State private var isShown = false

    var body: some View {
        CapsuleProgress(value: isShown ? Double(limit.percent) / 100 : 0)
            .tint(Color(budgetStatus: limit.status))
            .revealOnAppear($isShown)
    }
}
