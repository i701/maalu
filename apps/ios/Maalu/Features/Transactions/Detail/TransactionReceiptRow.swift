import Foundation

/// One line of a transaction's receipt: what it is and its value.
struct TransactionReceiptRow: Identifiable {
    let label: LocalizedStringResource
    let value: String

    var id: String { String(localized: label) }

    /// The details a transaction has, in reading order; a line it has nothing for is left out.
    static func rows(for transaction: Transaction) -> [TransactionReceiptRow] {
        var rows: [TransactionReceiptRow] = []
        if let of = transaction.refundOf {
            rows.append(TransactionReceiptRow(label: "Refund of", value: "\(of.vendorName ?? of.category) · \(MoneyFormat.string(of.amount, currency: of.currency))"))
        }
        if RefundRules.refunded(transaction) > 0 {
            rows.append(TransactionReceiptRow(label: "Refunded", value: refundedText(of: transaction)))
        }
        if transaction.type != .transfer {
            if let vendor = transaction.vendor { rows.append(TransactionReceiptRow(label: "Vendor", value: vendor.name)) }
            rows.append(TransactionReceiptRow(label: "Paid with", value: String(localized: transaction.paymentMethod.title)))
        }
        if let account = transaction.account {
            rows.append(TransactionReceiptRow(label: transaction.type == .transfer ? "From" : "Account", value: account.name))
        }
        if let toAccount = transaction.toAccount { rows.append(TransactionReceiptRow(label: "To", value: toAccount.name)) }
        if let received = transaction.toAmount.flatMap(Money.decimal), let toAccount = transaction.toAccount {
            rows.append(TransactionReceiptRow(label: "Arrived", value: MoneyFormat.string(received, currency: toAccount.currency)))
        }
        if let rate = Money.decimal(transaction.exchangeRate), rate != 1 {
            rows.append(TransactionReceiptRow(label: "Exchange rate", value: rate.formatted()))
        }
        if let card = transaction.card { rows.append(TransactionReceiptRow(label: "Card", value: card.name)) }
        if let subscription = transaction.subscription { rows.append(TransactionReceiptRow(label: "Subscription", value: subscription.name)) }
        if let group = transaction.group { rows.append(TransactionReceiptRow(label: "Group", value: group.name)) }
        if !transaction.tags.isEmpty { rows.append(TransactionReceiptRow(label: "Tags", value: transaction.tags.map(\.name).formatted())) }
        return rows
    }

    private static func refundedText(of transaction: Transaction) -> String {
        let refunded = RefundRules.refunded(transaction)
        let amount = MoneyFormat.string(refunded, currency: transaction.currency)
        return RefundRules.canRefund(transaction) ? amount : String(localized: "Fully refunded, \(amount)")
    }
}
