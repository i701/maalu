import SwiftUI

struct TransactionsView: View {
    @Environment(Session.self) private var session
    @Environment(\.dismiss) private var dismiss
    @State private var model: TransactionsModel
    /// Shown over another screen, so it needs its own way out.
    private let isSheet: Bool
    @State private var isAdding = false
    @State private var isFiltering = false
    @State private var opened: Transaction?
    @State private var options = FilterOptionsModel()
    @State private var notice: String?
    @State private var selection = TransactionSelection()
    @State private var isBulkEditing = false
    @State private var isConfirmingDelete = false
    @FocusState private var isSearchFocused: Bool
    @State private var listTop: CGFloat = 0
    @AppStorage(TransactionsLayout.key) private var layout = TransactionsLayout.list
    /// How far the list scrolls before the title takes a day's name: about the search card.
    private static let topSlack: CGFloat = 60

    init(filter: TransactionFilter = TransactionFilter(), isSheet: Bool = false) {
        _model = State(initialValue: TransactionsModel(filter: filter))
        self.isSheet = isSheet
    }

    var body: some View {
        NavigationStack {
            SurfaceList(keepsSections: true) {
                TransactionSearchCard(
                    text: $model.filter.text,
                    type: $model.filter.type,
                    planned: $model.filter.planned,
                    chips: chips,
                    totals: model.displayedTotals,
                    filterCount: model.filter.detailCount,
                    onFilters: { isFiltering = true },
                    onRemove: remove,
                    isFocused: $isSearchFocused
                )
                .listRowInsets(EdgeInsets(top: 8, leading: 16, bottom: 12, trailing: 16))
                .listRowBackground(Color.clear)
                .listRowSeparator(.hidden)
                if model.shownDay != nil {
                    TimelineSection(model: model, selection: selection, onTap: tap, onHold: hold, retry: reloadNow, clearFilters: clearFilters)
                } else if model.isEmpty {
                    // a row under the card, not an overlay on the whole list: a centred overlay lands on the card when the keyboard leaves little room
                    TransactionsPlaceholder(model: model, retry: reloadNow, clearFilters: clearFilters)
                        .frame(maxWidth: .infinity)
                        .padding(.top, 24)
                        .listRowBackground(Color.clear)
                        .listRowSeparator(.hidden)
                }
                if !model.transferSuggestions.isEmpty {
                    SurfaceSections {
                        TransferSuggestionsSection(suggestions: model.transferSuggestions, onChanged: changed, onFailed: { notice = $0 })
                    }
                }
                ForEach(model.shownDay == nil ? model.days : []) { day in
                    TransactionDaySection(day: day, topBarLine: listTop, onReachTop: { model.topDayID = day.id }, selection: selection, onTap: tap, onHold: hold)
                }
                if model.shownDay == nil && model.hasMore {
                    if model.errorMessage == nil {
                        ProgressView()
                            .frame(maxWidth: .infinity)
                            .listRowBackground(Color.clear)
                            .task { await loadMore() }
                    } else {
                        Button("Try again", action: retryMore)
                            .listRowBackground(Color.clear)
                    }
                }
            }
            .listStyle(.plain)
            // on the list, before any sheet: a sheet declared inside it inherits the refresh, and the transaction form's sideways pages could then be dragged up and down
            .refreshable { await reload() }
            .environment(\.defaultMinListRowHeight, 32)
            // the list's frame starts where the bar ends, and moves as the large title collapses
            .onGeometryChange(for: CGFloat.self) { $0.frame(in: .global).minY } action: { listTop = $0 }
            // back at the top, where the search card is in view, the title says today again
            .onScrollGeometryChange(for: Bool.self) { $0.contentOffset.y + $0.contentInsets.top < Self.topSlack } action: { model.isAtTop = $1 }
            .scrollDismissesKeyboard(.immediately)
            .simultaneousGesture(TapGesture().onEnded { isSearchFocused = false })
            .gradientHeader()
            // the card's height is the list's to change, so the animation has to be here and not inside the row
            .animation(.smooth(duration: 0.25), value: model.displayedTotals != nil)
            .animation(.smooth(duration: 0.25), value: chips.map(\.id))
            .navigationTitle("Transactions")
            .datedTitle(selection.isSelecting ? Text(selection.isWide ? "All \(selection.count) matching are selected" : "\(selection.count) selected") : Text(model.titleDates))
            .sensoryFeedback(.selection, trigger: selection.count)
            .toolbar {
                if isSheet && !selection.isSelecting {
                    ToolbarItem(placement: .cancellationAction) {
                        Button("Close", systemImage: "xmark", action: dismiss.callAsFunction)
                    }
                }
                if selection.isSelecting {
                    ToolbarItemGroup(placement: .primaryAction) {
                        TransactionSelectionMenu(selection: selection, onEdit: { isBulkEditing = true }, onDelete: { isConfirmingDelete = true }, onSelectAll: selectAll)
                        Button("Done", action: selection.finish)
                    }
                } else {
                    ToolbarItemGroup {
                        if let day = model.shownDay, !Calendar.current.isDateInToday(day) {
                            Button("Go to Today", systemImage: "arrow.uturn.backward", action: showToday)
                        }
                        Button("Select", systemImage: "checkmark.circle", action: selection.start)
                    }
                    ToolbarItem(placement: .primaryAction) {
                        Button("Add Transaction", systemImage: "plus") { isAdding = true }
                    }
                }
            }
            .sheet(item: $opened) { transaction in
                NavigationStack {
                    TransactionDetailView(model: model, id: transaction.id)
                }
                .presentationDetents([.large])
            }
            .sheet(isPresented: $isFiltering) {
                TransactionFiltersView(filter: model.filter) { model.filter = $0 }
            }
            .sheet(isPresented: $isAdding) {
                TransactionFormView(onSaved: reloadNow)
            }
            .alert("Transactions", isPresented: Binding(get: { notice != nil }, set: { if !$0 { notice = nil } })) {
            } message: {
                Text(notice ?? "")
            }
            .sheet(isPresented: $isBulkEditing) {
                BulkEditView(selection: selection, onDone: bulkDone)
            }
            .warningHaptic(when: isConfirmingDelete)
            .confirmationDialog("Delete \(TransactionSelection.transactionCount(selection.count))?", isPresented: $isConfirmingDelete, titleVisibility: .visible) {
                Button("Delete", role: .destructive, action: trash)
            } message: {
                Text("They move to the trash.")
            }
            // a filtered list shown over another screen stays a list
            .onChange(of: layout, initial: true) { model.isTimeline = layout == .timeline && !isSheet }
            .onChange(of: model.effectiveFilter) { selection.clearPicks() }
            .task(id: model.effectiveFilter) { await reload(debounced: !model.filter.text.isEmpty) }
            .task(id: isFiltering) { await loadOptions() }
        }
    }

    private var chips: [TransactionFilterChip] {
        // the type and planned are the quick filters in the card, so they are not chips as well
        model.filter.chips(accounts: options.accounts, categories: options.categories, cards: options.cards, tags: options.tags)
            .filter { $0.kind != .type && $0.kind != .planned }
    }

    private func remove(_ chip: TransactionFilterChip) {
        model.filter = model.filter.removing(chip.kind)
    }

    private func loadOptions() async {
        guard let api = session.api else { return }
        await options.load(using: api)
    }

    private func reload(debounced: Bool = false) async {
        guard let api = session.api else { return }
        await model.reload(using: api, debounced: debounced)
    }

    private func loadMore() async {
        guard let api = session.api else { return }
        await model.loadMore(using: api)
    }

    private func reloadNow() {
        Task { await reload() }
    }

    private func changed(_ message: String) {
        notice = message
        reloadNow()
    }

    /// A tap opens a transaction, or ticks it while rows are being picked.
    private func tap(_ transaction: Transaction) {
        if selection.isSelecting {
            selection.toggle(transaction.id)
        } else {
            opened = transaction
        }
    }

    /// Press and hold starts picking with this row ticked; while picking it ticks or unticks like a tap.
    private func hold(_ transaction: Transaction) {
        if !selection.isSelecting { selection.start() }
        selection.toggle(transaction.id)
    }

    private func selectAll() {
        Task {
            guard let api = session.api else { return }
            if let message = await selection.selectAll(loaded: model.loadedIDs, matching: model.matchCount, filter: model.effectiveFilter, using: api) {
                notice = message
            }
        }
    }

    private func trash() {
        Task {
            guard let api = session.api else { return }
            bulkDone(await selection.trash(using: api))
        }
    }

    /// The rows changed, so they are picked no more and the list is read again.
    private func bulkDone(_ message: String) {
        selection.finish()
        changed(message)
    }

    private func showToday() {
        model.selectedDay = Calendar.current.startOfDay(for: .now)
    }

    private func clearFilters() {
        model.filter = TransactionFilter()
    }

    private func retryMore() {
        Task { await loadMore() }
    }
}
