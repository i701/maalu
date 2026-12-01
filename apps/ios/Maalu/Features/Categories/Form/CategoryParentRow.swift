import SwiftUI

/// Which category this one sits under, or why it cannot sit under any.
struct CategoryParentRow: View {
    @Bindable var model: CategoryFormModel

    var body: some View {
        Group {
            if model.parentChoices.isEmpty {
                Text(model.isSalary ? "The default Salary category is top-level." : "A category with sub-categories cannot be nested.")
                    .foregroundStyle(.secondary)
            } else {
                HStack {
                    Text("Parent")
                        .accessibilityHidden(true)
                    Spacer()
                    Picker("Parent", selection: $model.draft.parentId) {
                        Text("None").tag(String?.none)
                        ForEach(model.parentChoices) { category in
                            Text(category.name).tag(Optional(category.id))
                        }
                    }
                }
            }
        }
        .frame(maxWidth: .infinity, minHeight: 32, alignment: .leading)
        .padding(.horizontal, Spacing.card)
        .padding(.vertical, 10)
        .card(radius: 20)
    }
}
