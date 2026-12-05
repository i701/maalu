import SwiftUI

/// A node on the thread beside the transaction's card; its time, when it has one, sits over the title.
struct TimelineEntryRow: View {
    let transaction: Transaction
    let joinsAbove: Bool
    let joinsBelow: Bool
    /// Nil while rows are not being picked.
    let isPicked: Bool?

    var body: some View {
        HStack(spacing: 10) {
            TimelineNode(transaction: transaction, joinsAbove: joinsAbove, joinsBelow: joinsBelow)
            HStack {
                if let isPicked {
                    Image(systemName: isPicked ? "checkmark.circle.fill" : "circle")
                        .foregroundStyle(isPicked ? Color.accentColor : Color.secondary)
                }
                VStack(alignment: .leading, spacing: 4) {
                    if let time = transaction.transactionTime.flatMap({ ClockTime.date($0) }) {
                        Text(time, format: .dateTime.hour().minute())
                            .font(.app(.caption2).weight(.semibold))
                            .foregroundStyle(Color.inkSecondary)
                    }
                    TransactionRow(transaction: transaction)
                }
            }
            .padding(12)
            // just the hairline: a higher level casts its shadow from white shapes, which show through while the row fades in
            .card(radius: Radius.tile, elevation: 0)
            .padding(.vertical, 5)
        }
    }
}
