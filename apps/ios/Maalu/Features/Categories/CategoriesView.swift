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
    @State private var showing: Category?
    @State private var isAddingLimit = false

    var body: some View {
        @Bindable var model = model
        SurfaceList(keepsSections: true) {
            SurfaceSections {
                if let message = model.errorMessage {
                    Text(message).foregroundStyle(.red)
                }
            }
            CategoriesSummary(model: model, retry: reloadNow, onAddLimit: { isAddingLimit = true })
                .listRowBackground(Color.clear)
                .listRowSeparator(.hidden)
            if !model.categories.isEmpty, model.currency != nil || model.periodFailed {
                CategorySearchField(text: $model.search)
                    .listRowBackground(Color.clear)
                    .listRowSeparator(.hidden)
                if model.rows.isEmpty {
                    // a row under the field, not an overlay: the keyboard would push a centred one onto it
                    ContentUnavailableView.search
                        .listRowBackground(Color.clear)
                        .listRowSeparator(.hidden)
                }
            }
            ForEach(model.currency != nil || model.periodFailed ? model.groups : []) { group in
                CategoryGroupSection(group: group, model: model, onOpen: { showing = $0 }, onEdit: { sheet = .edit($0) }, onMerge: { merging = $0 }, onDelete: confirmDelete)
            }
        }
        .listStyle(.plain)
        // before the sheets, so the forms they open do not inherit it
        .refreshable { await load() }
        .scrollDismissesKeyboard(.immediately)
        .environment(\.defaultMinListRowHeight, 32)
        .overlay { CategoriesPlaceholder(model: model) }
        .environment(\.revealScreen, "categories")
        .gradientHeader(.accentPink)
        .navigationTitle("Categories")
        .navigationBarTitleDisplayMode(.inline)
        .datedTitle(model.period?.label() ?? "")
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
                    Button("Needs and wants", systemImage: "slider.horizontal.3") { isSorting = true }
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
                SortKindsSheet(categories: model.categories, totals: model.totals?.categories, period: model.period?.label(), onSaved: reloadNow)
            }
            .accentTint(.accentPink)
        }
        .warningHaptic(when: isConfirmingDelete)
        .confirmationDialog("Delete this category?", isPresented: $isConfirmingDelete, titleVisibility: .visible) {
            Button("Delete", role: .destructive, action: deleteSelected)
        } message: {
            Text(deleting.map { "Every transaction, item and subscription in \($0.name) loses its category." } ?? "")
        }
        .alert("Something went wrong", item: $errorMessage) { _ in
        } message: { message in
            Text(message)
        }
        .sheet(isPresented: $isAddingLimit) {
            if let budget = model.budget {
                BudgetLineFormView(budget: budget, onSaved: reloadNow)
                    .accentTint(.accentPink)
            }
        }
        .sheet(item: $showing) { category in
            CategoryDetailView(id: category.id, categories: model, onChanged: reloadNow)
                .accentTint(.accentPink)
        }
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

    private func confirmDelete(_ category: Category) {
        deleting = category
        isConfirmingDelete = true
    }

    private func deleteSelected() {
        guard let category = deleting else { return }
        Task {
            guard let api = session.api else { return }
            errorMessage = await model.delete(category, using: api)
        }
    }
}
