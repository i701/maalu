import SwiftUI

/// Income is green with a plus, an expense red with a minus, and a transfer has no direction so it stays neutral. In light mode the colours are the deeper ones, so they read on the sky blue backdrop; the system ones suit midnight.
struct TransactionAmount: View {
    let transaction: Transaction
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        if let value = transaction.signedAmount {
            if transaction.type == .transfer {
                MoneyText(value, currency: transaction.currency)
            } else {
                MoneyText(value, currency: transaction.currency, sign: .always())
                    .foregroundStyle(transaction.type.moneyColor(scheme))
            }
        } else {
            Text(transaction.amount)
        }
    }
}
