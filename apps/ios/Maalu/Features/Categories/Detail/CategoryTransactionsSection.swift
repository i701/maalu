import SwiftUI

/// The picked period's latest transactions, by day in tiles as the Transactions screen draws them.
struct CategoryTransactionsSection: View {
    let transactions: [Transaction]
    let onOpen: (Transaction) -> Void
    let onShowAll: () -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            if transactions.isEmpty {
                Text("No transactions in this period.")
                    .foregroundStyle(.secondary)
                    .frame(maxWidth: .infinity)
            }
            ForEach(TransactionDay.grouping(transactions)) { day in
                VStack(alignment: .leading, spacing: 8) {
                    Text(day.heading())
                        .font(.app(.subheadline))
                        .bold()
                        .foregroundStyle(.secondary)
                        .padding(.horizontal, 4)
                        .accessibilityAddTraits(.isHeader)
                    VStack(spacing: 2) {
                        ForEach(day.transactions) { transaction in
                            let shape = UnevenRoundedRectangle.tile(isFirst: day.transactions.first?.id == transaction.id, isLast: day.transactions.last?.id == transaction.id)
                            Button { onOpen(transaction) } label: {
                                TransactionRow(transaction: transaction)
                                    .padding(.horizontal, 14)
                                    .padding(.vertical, 8)
                                    .background(Color(.secondarySystemGroupedBackground), in: shape)
                                    .contentShape(shape)
                            }
                            .buttonStyle(.plain)
                        }
                    }
                }
            }
            if !transactions.isEmpty {
                Button("Show All", action: onShowAll)
                    .frame(maxWidth: .infinity)
            }
        }
    }
}
