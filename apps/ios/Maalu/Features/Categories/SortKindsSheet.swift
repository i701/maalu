import SwiftUI

/// Sort every category into need or want at once, watching what it does to the period's split.
struct SortKindsSheet: View {
    @Environment(Session.self) private var session
    @Environment(\.dismiss) private var dismiss
    @State private var model: SortKindsModel
    private let period: String?
    private let onSaved: () -> Void

    init(categories: [Category], totals: [CategoryTotal]?, period: String?, onSaved: @escaping () -> Void) {
        _model = State(initialValue: SortKindsModel(categories: categories, totals: totals))
        self.period = period
        self.onSaved = onSaved
    }

    var body: some View {
        NavigationStack {
            ScrollView {
                LazyVStack(spacing: 16) {
                    if let totals = model.previewTotals {
                        KindSplitCard(totals: totals, period: period)
                    }
                    if let message = model.errorMessage {
                        Text(message).foregroundStyle(.red)
                    }
                    let families = model.families
                    LazyVStack(spacing: 4) {
                        ForEach(families, id: \.first?.id) { family in
                            let shape = UnevenRoundedRectangle.tile(isFirst: family.first?.id == families.first?.first?.id, isLast: family.first?.id == families.last?.first?.id)
                            VStack(spacing: 4) {
                                ForEach(family) { SortKindsRow(row: $0, model: model) }
                            }
                            .padding(.horizontal, 12)
                            .padding(.vertical, 6)
                            .background(Color(.secondarySystemGroupedBackground), in: shape)
                        }
                    }
                    Text("A need is something you cannot go without; a want is everything else.")
                        .font(.app(.footnote))
                        .foregroundStyle(.secondary)
                }
                .padding(.horizontal, Spacing.screen)
                .padding(.vertical, 8)
            }
            .safeAreaBar(edge: .bottom) {
                FloatingSaveButton(title: saveTitle, isSaving: model.isSaving, isEnabled: model.changedCount > 0, action: save)
            }
            .gradientHeader(.accentPink)
            .saving(model.isSaving)
            .navigationTitle("Needs and wants")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Cancel", role: .cancel) { dismiss() }.disabled(model.isSaving)
                }
            }
        }
    }

    private var saveTitle: LocalizedStringResource {
        switch model.changedCount {
        case 0: "Save"
        case 1: "Save 1 Change"
        default: "Save \(model.changedCount) Changes"
        }
    }

    private func save() {
        Task {
            guard let api = session.api, await model.save(using: api) else { return }
            onSaved()
            dismiss()
        }
    }
}
