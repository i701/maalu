import SwiftUI

struct TransactionsPreviewSection: View {
    let title: LocalizedStringResource
    let transactions: [Transaction]
    let emptyText: LocalizedStringResource
    let onOpen: (Transaction) -> Void
    var onShowAll: (() -> Void)?

    var body: some View {
        CardSection {
            if transactions.isEmpty {
                Text(emptyText).foregroundStyle(.secondary)
            }
            ForEach(transactions) { transaction in
                Button { onOpen(transaction) } label: {
                    TransactionRow(transaction: transaction)
                        .contentShape(.rect)
                }
                .buttonStyle(.pressableRow)
            }
            if let onShowAll, !transactions.isEmpty {
                Button("Show All", action: onShowAll)
            }
        } header: {
            SectionTitle(title)
        }
    }
}
