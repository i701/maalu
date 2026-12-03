import SwiftUI

/// What a transaction's receipt says: its amount centred on top, a tear line, then what it is made of, and its note.
struct TransactionReceiptContent: View {
    let transaction: Transaction

    var body: some View {
        VStack(spacing: 16) {
            TransactionDetailHeader(transaction: transaction)
            TearLine()
            VStack(spacing: 10) {
                ForEach(TransactionReceiptRow.rows(for: transaction)) { row in
                    ReceiptLine(label: Text(row.label), value: row.value)
                }
            }
            // with no vendor the description is already the title above
            if let note = transaction.description, !note.isEmpty, note != transaction.rowTitle {
                TearLine()
                VStack(alignment: .leading, spacing: 4) {
                    Text("Note")
                        .foregroundStyle(.secondary)
                    Text(note)
                }
                .font(.app(.subheadline))
                .frame(maxWidth: .infinity, alignment: .leading)
                .accessibilityElement(children: .combine)
            }
        }
    }
}
