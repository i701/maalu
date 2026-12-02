import SwiftUI

struct TransactionDaySection: View {
    let day: TransactionDay
    /// Where the top bar ends, and what to call as a row of this day passes under it.
    let topBarLine: CGFloat
    let onReachTop: () -> Void
    let selection: TransactionSelection
    let onTap: (Transaction) -> Void
    /// Press and hold starts picking with this row ticked.
    let onHold: (Transaction) -> Void

    var body: some View {
        Section {
            // a row, not a section header: a header would pin itself over the rows, and the title already says the day
            Text(day.heading())
                .font(.app(.subheadline))
                .foregroundStyle(.secondary)
                .accessibilityAddTraits(.isHeader)
                .frame(maxWidth: .infinity, alignment: .leading)
                // before the list row modifiers: after them, it loses them
                .onCrossingTopBar(at: topBarLine, perform: onReachTop)
                .listRowSeparator(.hidden)
                .listRowBackground(Color.clear)
                .listRowInsets(EdgeInsets(top: 12, leading: Spacing.screen + 4, bottom: 6, trailing: Spacing.screen))
            ForEach(day.transactions) { transaction in
                HStack {
                    if selection.isSelecting {
                        Image(systemName: selection.contains(transaction.id) ? "checkmark.circle.fill" : "circle")
                            .foregroundStyle(selection.contains(transaction.id) ? Color.accentColor : Color.secondary)
                    }
                    TransactionRow(transaction: transaction)
                }
                .onCrossingTopBar(at: topBarLine, perform: onReachTop)
                .contentShape(.rect)
                .listRowSeparator(.hidden)
                // the cards' fill, inset as a tile with a 2pt gap; a plain list's own would be pure black in dark mode
                .listRowBackground(
                    UnevenRoundedRectangle.tile(isFirst: day.transactions.first?.id == transaction.id, isLast: day.transactions.last?.id == transaction.id)
                        .fill(Color(.secondarySystemGroupedBackground))
                        .padding(.horizontal, Spacing.screen)
                        .padding(.vertical, 1)
                )
                .listRowInsets(EdgeInsets(top: 8, leading: Spacing.screen + 14, bottom: 8, trailing: Spacing.screen + 14))
                .onTapGesture { onTap(transaction) }
                .onLongPressGesture { onHold(transaction) }
                .accessibilityAddTraits(selection.contains(transaction.id) ? [.isButton, .isSelected] : .isButton)
                .accessibilityAction(named: "Select") { onHold(transaction) }
            }
        }
    }
}
