import SwiftUI

/// The limits as groups: the ones over or close first, then the monthly ones on track, then those for set dates on track.
struct BudgetLimitsSection: View {
    let budget: Budget

    var body: some View {
        let monthly = budget.lines.map(BudgetListItem.init)
        let setDates = budget.fixedLinesInPeriod.map(BudgetListItem.init)
        let urgent = BudgetListItem.urgentFirst((monthly + setDates).filter(\.needsALook))
        let onTrack = monthly.filter { !$0.needsALook }
        let onTrackForDates = setDates.filter { !$0.needsALook }
        if monthly.isEmpty && setDates.isEmpty {
            CardSection {
                Text("No limits yet. A limit is an amount you allow yourself to spend on some categories each month.")
                    .foregroundStyle(.secondary)
            } header: {
                SectionTitle("Limits")
            }
        }
        if !urgent.isEmpty {
            BudgetItemsCard(title: "Needs a look", items: urgent) { BudgetAttentionRow(item: $0) }
        }
        if !onTrack.isEmpty {
            BudgetItemsCard(title: "On track", items: onTrack) { BudgetCompactRow(item: $0) }
        }
        if !onTrackForDates.isEmpty {
            BudgetItemsCard(title: "For set dates", items: onTrackForDates) { BudgetCompactRow(item: $0) }
        }
    }
}
