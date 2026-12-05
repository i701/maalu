import SwiftUI

/// The day strip, the chosen day's totals and its transactions on a thread, hour by hour.
struct TimelineSection: View {
    @Bindable var model: TransactionsModel
    let selection: TransactionSelection
    let onTap: (Transaction) -> Void
    /// Press and hold starts picking with this row ticked.
    let onHold: (Transaction) -> Void
    let retry: () -> Void
    let clearFilters: () -> Void

    var body: some View {
        Section {
            TimelineDayStrip(selection: $model.selectedDay)
                .listRowInsets(EdgeInsets(top: 0, leading: 0, bottom: 8, trailing: 0))
                .listRowBackground(Color.clear)
                .listRowSeparator(.hidden)
            if model.timeline.isEmpty {
                TimelinePlaceholder(model: model, retry: retry, clearFilters: clearFilters)
                    .frame(maxWidth: .infinity)
                    .padding(.top, 24)
                    .listRowBackground(Color.clear)
                    .listRowSeparator(.hidden)
            } else if let totals = model.dayTotals {
                TimelineSummary(totals: totals)
                    .listRowInsets(EdgeInsets(top: 8, leading: Spacing.screen + 4, bottom: 4, trailing: Spacing.screen))
                    .listRowBackground(Color.clear)
                    .listRowSeparator(.hidden)
            }
            TimelineRuler(
                transactions: model.timeline,
                isToday: Calendar.current.isDateInToday(model.selectedDay),
                selection: selection,
                onTap: onTap,
                onHold: onHold
            )
        }
    }
}
