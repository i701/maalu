import SwiftUI

/// The transaction as a paper receipt.
struct TransactionReceiptCard: View {
    let transaction: Transaction

    var body: some View {
        TransactionReceiptContent(transaction: transaction)
            .modifier(ReceiptPaper())
    }
}
