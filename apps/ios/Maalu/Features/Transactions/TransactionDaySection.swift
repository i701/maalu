import SwiftUI

struct TransactionDaySection: View {
    let day: TransactionDay
    let selection: TransactionSelection
    let onTap: (Transaction) -> Void
    /// Press and hold starts picking with this row ticked.
    let onHold: (Transaction) -> Void

    var body: some View {
        Section {
            ForEach(day.transactions) { transaction in
                HStack {
                    if selection.isSelecting {
                        Image(systemName: selection.contains(transaction.id) ? "checkmark.circle.fill" : "circle")
                            .foregroundStyle(selection.contains(transaction.id) ? Color.accentColor : Color.secondary)
                    }
                    TransactionRow(transaction: transaction)
                }
                .contentShape(.rect)
                .listRowSeparator(.hidden)
                // the cards' fill, inset as a tile with a 2pt gap; a plain list's own would be pure black in dark mode
                .listRowBackground(
                    UnevenRoundedRectangle.tile(isFirst: day.transactions.first?.id == transaction.id, isLast: day.transactions.last?.id == transaction.id)
                        .fill(Color(.secondarySystemGroupedBackground))
                        .padding(.horizontal, Spacing.screen)
                        .padding(.vertical, 1)
                )
                .listRowInsets(EdgeInsets(top: 13, leading: Spacing.screen + 14, bottom: 13, trailing: Spacing.screen + 14))
                .onTapGesture { onTap(transaction) }
                .onLongPressGesture { onHold(transaction) }
                .accessibilityAddTraits(selection.contains(transaction.id) ? [.isButton, .isSelected] : .isButton)
                .accessibilityAction(named: "Select") { onHold(transaction) }
            }
        } header: {
            Text(day.heading())
                .font(.subheadline)
                .textCase(nil)
                .padding(.horizontal, 4)
        }
    }
}
