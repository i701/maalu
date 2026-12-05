import SwiftUI

/// The chosen day as list rows: hour by hour down the thread, then what carries no time.
struct TimelineRuler: View {
    let transactions: [Transaction]
    let isToday: Bool
    let selection: TransactionSelection
    let onTap: (Transaction) -> Void
    let onHold: (Transaction) -> Void

    var body: some View {
        let hours = TimelineHour.ruler(transactions)
        let untimed = transactions.filter { $0.transactionTime == nil }
        let currentHour = isToday ? Calendar.current.component(.hour, from: .now) : nil

        ForEach(hours) { hour in
            if hour.transactions.isEmpty {
                HStack(spacing: 8) {
                    TimelineHourLabel(hour: hour.hour, isNow: hour.hour == currentHour, isBusy: false)
                    TimelineNode(transaction: nil, joinsAbove: hour.id != hours.first?.id, joinsBelow: hour.id != hours.last?.id)
                    Spacer()
                }
                .frame(height: 44)
                .modifier(TimelineRowStyle())
            } else {
                ForEach(hour.transactions) { transaction in
                    let isFirst = transaction.id == hour.transactions.first?.id
                    let isLast = transaction.id == hour.transactions.last?.id
                    HStack(spacing: 8) {
                        TimelineHourLabel(hour: isFirst ? hour.hour : nil, isNow: hour.hour == currentHour, isBusy: true)
                        entry(transaction, joinsAbove: !(isFirst && hour.id == hours.first?.id), joinsBelow: !(isLast && hour.id == hours.last?.id))
                    }
                    .modifier(TimelineRowStyle())
                    .modifier(TimelineRowActions(transaction: transaction, isSelected: selection.contains(transaction.id), onTap: onTap, onHold: onHold))
                }
            }
        }
        if !untimed.isEmpty {
            TimelineAnyTimeHeading()
                .listRowInsets(EdgeInsets(top: 14, leading: Spacing.screen, bottom: 2, trailing: Spacing.screen))
                .listRowBackground(Color.clear)
                .listRowSeparator(.hidden)
            ForEach(untimed) { transaction in
                entry(transaction, joinsAbove: transaction.id != untimed.first?.id, joinsBelow: transaction.id != untimed.last?.id)
                    .modifier(TimelineRowStyle())
                    .modifier(TimelineRowActions(transaction: transaction, isSelected: selection.contains(transaction.id), onTap: onTap, onHold: onHold))
            }
        }
    }

    private func entry(_ transaction: Transaction, joinsAbove: Bool, joinsBelow: Bool) -> TimelineEntryRow {
        TimelineEntryRow(
            transaction: transaction,
            joinsAbove: joinsAbove,
            joinsBelow: joinsBelow,
            isPicked: selection.isSelecting ? selection.contains(transaction.id) : nil
        )
    }
}
