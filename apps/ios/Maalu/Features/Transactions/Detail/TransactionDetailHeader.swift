import SwiftUI

/// The top of a receipt, centred: its category, its title, the amount big and in colour, when it was, and a few labels.
struct TransactionDetailHeader: View {
    let transaction: Transaction

    var body: some View {
        VStack(spacing: 8) {
            TransactionCategoryLabel(text: transaction.rowTag, tint: transaction.tint)
            Text(transaction.rowTitle)
                .font(.app(.headline))
                .multilineTextAlignment(.center)
            TransactionAmount(transaction: transaction)
                // the weight apart from the font: the amount reads the font to size itself
                .font(.app(.largeTitle))
                .fontWeight(.figure)
            if let when {
                Text(when)
                    .font(.app(.subheadline))
                    .foregroundStyle(.secondary)
            }
            if hasLabels {
                HStack(spacing: 6) {
                    if transaction.planned { TransactionStatusPill(transaction: transaction) }
                    if transaction.isRefund { TransactionDetailChip(text: String(localized: "Refund"), tint: .orange) }
                    if RefundRules.refunded(transaction) > 0 {
                        TransactionDetailChip(text: RefundRules.canRefund(transaction) ? String(localized: "Partly refunded") : String(localized: "Fully refunded"), tint: .orange)
                    }
                }
            }
        }
        .frame(maxWidth: .infinity)
    }

    private var hasLabels: Bool {
        transaction.planned || transaction.isRefund || RefundRules.refunded(transaction) > 0
    }

    private var when: String? {
        guard let date = ISODate.date(transaction.transactionDate) else { return nil }
        let day = date.formatted(.dateTime.weekday(.wide).day().month(.wide).year())
        guard let time = transaction.transactionTime else { return day }
        return "\(day), \(time.prefix(5))"
    }
}
