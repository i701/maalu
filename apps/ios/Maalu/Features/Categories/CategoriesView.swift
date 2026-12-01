import SwiftUI

struct CategoriesView: View {
    @Environment(Session.self) private var session
    @State private var model = CategoriesModel()
    @State private var sheet: CategorySheet?
    @State private var merging: Category?
    @State private var deleting: Category?
    @State private var isConfirmingDelete = false
    @State private var isSorting = false
    @State private var errorMessage: String?
    @State private var showingSpend: Category?

    var body: some View {
        List {
            if let message = model.errorMessage {
                Text(message).foregroundStyle(.red)
            }
            CategoriesPeriodSection(model: model, retry: reloadNow)
            Section {
                ForEach(model.visible) { category in
                    CategoryListRow(category: category, model: model, onEdit: { sheet = .edit(category) }, onShowTransactions: { showingSpend = category })
                    .swipeActions(edge: .trailing) {
                        if !category.isSalary {
                            Button("Delete", systemImage: "trash", role: .destructive) {
                                deleting = category
                                isConfirmingDelete = true
                            }
                            Button("Merge", systemImage: "arrow.triangle.merge") { merging = category }
                        }
                    }
                }
            }
        }
        .overlay { CategoriesPlaceholder(model: model) }
        .gradientHeader(.accentPink)
        .navigationTitle("Categories")
        .navigationBarTitleDisplayMode(.inline)
        .searchable(text: $model.search, prompt: "Search categories")
        .navigationSubtitle(model.period?.label() ?? "")
        .toolbar {
            // plain buttons, not `PeriodSwitcher`: on a pushed screen its `ControlGroup` is drawn empty or pushes the menu out
            ToolbarItemGroup(placement: .topBarTrailing) {
                Button("Previous period", systemImage: "chevron.left", action: model.previousPeriod)
                    .disabled(!model.canStepBack)
                    .accentTint(.accentPink)
                Button("Next period", systemImage: "chevron.right", action: model.nextPeriod)
                    .disabled(!model.canStepForward)
                    .accentTint(.accentPink)
            }
            ToolbarSpacer(.fixed, placement: .topBarTrailing)
            ToolbarItem(placement: .topBarTrailing) {
                Menu("Options", systemImage: "ellipsis.circle") {
                    Button("Add Category", systemImage: "plus") { sheet = .add }
                    Button("Needs and wants", systemImage: "tune") { isSorting = true }
                }
                .accentTint(.accentPink)
            }
        }
        .sheet(item: $sheet) { sheet in
            Group {
                switch sheet {
                case .add: CategoryFormView(onSaved: reloadNow)
                case .edit(let category): CategoryFormView(editing: category, onSaved: reloadNow)
                }
            }
            .accentTint(.accentPink)
        }
        .sheet(item: $merging) { category in
            Group {
                MergeIntoSheet(category: category, targets: CategoryLogic.mergeTargets(from: model.categories, for: category)) { target in
                    await merge(category, into: target)
                }
            }
            .accentTint(.accentPink)
        }
        .sheet(isPresented: $isSorting) {
            Group {
                SortKindsSheet(categories: model.categories, onSaved: reloadNow)
            }
            .accentTint(.accentPink)
        }
        .confirmationDialog("Delete this category?", isPresented: $isConfirmingDelete, titleVisibility: .visible) {
            Button("Delete", role: .destructive, action: deleteSelected)
        } message: {
            Text(deleting.map { "Every transaction, item and subscription in \($0.name) loses its category." } ?? "")
        }
        .alert("Something went wrong", item: $errorMessage) { _ in
        } message: { message in
            Text(message)
        }
        .sheet(item: $showingSpend, onDismiss: reloadNow) { category in
            TransactionsView(filter: model.transactionFilter(for: category), isSheet: true)
        }
        .refreshable { await load() }
        .task(id: model.day) { await load() }
    }

    private func load() async {
        guard let api = session.api else { return }
        await model.load(using: api)
        await model.loadPeriod(using: api)
    }

    private func reloadNow() {
        Task { await load() }
    }

    private func merge(_ category: Category, into target: Category) async -> String? {
        guard let api = session.api else { return "Something went wrong." }
        return await model.merge(category, into: target, using: api)
    }

    private func deleteSelected() {
        guard let category = deleting else { return }
        Task {
            guard let api = session.api else { return }
            errorMessage = await model.delete(category, using: api)
        }
    }
}
