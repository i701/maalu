import SwiftUI

/// A titled card of limits, each opening its own screen, drawn by `row`.
struct BudgetItemsCard<Row: View>: View {
    let title: LocalizedStringResource
    let items: [BudgetListItem]
    @ViewBuilder let row: (BudgetListItem) -> Row

    var body: some View {
        CardSection {
            ForEach(items) { item in
                CardLink(value: item.route) {
                    row(item)
                }
            }
        } header: {
            SectionTitle(title)
        }
    }
}
