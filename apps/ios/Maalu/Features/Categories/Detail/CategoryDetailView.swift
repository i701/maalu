import SwiftUI

/// A category opened from the tree: whether it stayed inside its limit lately, and the transactions of the period picked.
struct CategoryDetailView: View {
    let id: String
    let categories: CategoriesModel
    let onChanged: () -> Void
    @Environment(Session.self) private var session
    @Environment(\.dismiss) private var dismiss
    @State private var model = CategoryDetailModel()
    @State private var editing: Category?
    @State private var opened: Transaction?
    @State private var isShowingAll = false
    /// Goes up when something may have changed, to load again.
    @State private var version = 0

    private var category: Category? { categories.categories.first { $0.id == id } }

    var body: some View {
        NavigationStack {
            CardPage(elevation: 0) {
                if let message = model.errorMessage {
                    Button("\(message) Try again", systemImage: "arrow.clockwise", action: reload)
                }
                if let period = model.selected {
                    CategoryHistoryCard(model: model, period: period)
                    CategoryMetricsSection(periods: model.periods, currency: model.currency)
                    CategoryTransactionsSection(transactions: model.transactions, onOpen: { opened = $0 }, onShowAll: { isShowingAll = true })
                }
            }
            .overlay { if model.isLoading { ProgressView() } }
            .gradientHeader(.accentPink)
            .navigationTitle(category?.path ?? "")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Close", systemImage: "xmark", action: close)
                }
                ToolbarItem(placement: .primaryAction) {
                    Button("Edit", systemImage: "pencil") { editing = category }
                }
            }
            .sheet(item: $editing) { category in
                CategoryFormView(editing: category, onSaved: changed)
                    .accentTint(.accentPink)
            }
            .sheet(item: $opened, onDismiss: changed) { transaction in
                TransactionPreviewSheet(transaction: transaction)
            }
            .sheet(isPresented: $isShowingAll, onDismiss: changed) {
                TransactionsView(filter: model.transactionFilter(categoryID: id), isSheet: true)
            }
        }
        .task(id: version) { await load() }
        .task(id: "\(model.selected?.id ?? "") \(version)") { await loadTransactions() }
    }

    private func close() {
        dismiss()
    }

    private func reload() {
        version += 1
    }

    private func changed() {
        reload()
        onChanged()
    }

    private func load() async {
        guard let api = session.api, let category else { return }
        await model.load(category, to: categories.day ?? .now, using: api)
    }

    private func loadTransactions() async {
        guard let api = session.api else { return }
        await model.loadTransactions(categoryID: id, using: api)
    }
}
