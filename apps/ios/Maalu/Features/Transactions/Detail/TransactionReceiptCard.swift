import SwiftUI

/// The transaction as a paper receipt: its amount centred on top, a dashed tear line, then what it is made of, with a torn bottom edge.
struct TransactionReceiptCard: View {
    let transaction: Transaction

    var body: some View {
        VStack(spacing: 16) {
            TransactionDetailHeader(transaction: transaction)
            DashedLine()
                .stroke(.separator, style: StrokeStyle(lineWidth: 1, dash: [5, 4]))
                .frame(height: 1)
            VStack(spacing: 10) {
                ForEach(TransactionReceiptRow.rows(for: transaction)) { row in
                    HStack(alignment: .firstTextBaseline, spacing: 16) {
                        Text(row.label)
                            .foregroundStyle(.secondary)
                        Spacer(minLength: 0)
                        Text(row.value)
                            .multilineTextAlignment(.trailing)
                    }
                    .font(.app(.subheadline))
                    .accessibilityElement(children: .combine)
                }
            }
            if let note = transaction.description, !note.isEmpty {
                DashedLine()
                    .stroke(.separator, style: StrokeStyle(lineWidth: 1, dash: [5, 4]))
                    .frame(height: 1)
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
        .padding(.horizontal, Spacing.card)
        .padding(.top, Spacing.card + 4)
        .padding(.bottom, Spacing.card + 12)
        .frame(maxWidth: .infinity)
        .background(Color(.secondarySystemGroupedBackground), in: ReceiptShape())
        .shadow(color: .black.opacity(0.05), radius: 24, y: 12)
    }
}
