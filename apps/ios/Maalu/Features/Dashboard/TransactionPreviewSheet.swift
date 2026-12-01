import SwiftUI

/// A transaction opened from a Dashboard preview row.
struct TransactionPreviewSheet: View {
    @State private var model: TransactionsModel
    private let id: String

    init(transaction: Transaction) {
        _model = State(initialValue: TransactionsModel(showing: transaction))
        id = transaction.id
    }

    var body: some View {
        NavigationStack {
            TransactionDetailView(model: model, id: id)
        }
        .presentationDetents([.large])
    }
}
