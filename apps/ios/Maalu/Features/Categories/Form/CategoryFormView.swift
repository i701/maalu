import SwiftUI

struct CategoryFormView: View {
    @Environment(Session.self) private var session
    @Environment(\.dismiss) private var dismiss
    @State private var model: CategoryFormModel
    private let onSaved: () -> Void

    init(editing category: Category? = nil, onSaved: @escaping () -> Void) {
        _model = State(initialValue: CategoryFormModel(editing: category))
        self.onSaved = onSaved
    }

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(spacing: 16) {
                    CategoryColorCard(model: model)
                    Picker("Need or want", selection: $model.draft.kind) {
                        Text(String(localized: CategoryKind.need.title)).tag(Optional(CategoryKind.need))
                        Text("Not sorted").tag(CategoryKind?.none)
                        Text(String(localized: CategoryKind.want.title)).tag(Optional(CategoryKind.want))
                    }
                    .pickerStyle(.segmented)
                    .controlSize(.large)
                    CategoryParentRow(model: model)
                    if let message = model.errorMessage {
                        Text(message).foregroundStyle(.red)
                    }
                }
                .padding(.horizontal, Spacing.screen)
                .padding(.vertical, 8)
            }
            .scrollDismissesKeyboard(.interactively)
            .safeAreaBar(edge: .bottom) {
                FloatingSaveButton(isSaving: model.isSaving, isEnabled: model.canSave, action: save)
            }
            .gradientHeader(.accentPink)
            .saving(model.isSaving)
            .navigationTitle(model.isEditing ? "Edit Category" : "New Category")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Cancel", role: .cancel) { dismiss() }.disabled(model.isSaving)
                }
            }
            .task { await load() }
        }
    }

    private func load() async {
        guard let api = session.api else { return }
        await model.load(using: api)
    }

    private func save() {
        Task {
            guard let api = session.api, await model.save(using: api) else { return }
            onSaved()
            dismiss()
        }
    }
}
