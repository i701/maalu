import SwiftUI

/// The colour dial with the name inside it.
struct CategoryColorCard: View {
    @Bindable var model: CategoryFormModel
    @Environment(\.dynamicTypeSize) private var typeSize

    var body: some View {
        VStack(spacing: 12) {
            // at the largest sizes the name does not fit inside the arc
            let layout = typeSize.isAccessibilitySize ? AnyLayout(VStackLayout(spacing: 16)) : AnyLayout(ZStackLayout(alignment: .bottom))
            layout {
                ColorDial(selection: $model.draft.color)
                CategoryNameField(name: $model.draft.name, color: $model.draft.color, isNameLocked: model.isSalary, allowsAutomatic: !model.isEditing)
                    .frame(maxWidth: LimitGauge.width - 2 * LimitGauge.trackWidth - 24)
            }
            if model.isSalary {
                Text("The default Salary category keeps its name.")
                    .font(.app(.footnote))
                    .foregroundStyle(.secondary)
            }
        }
        .frame(maxWidth: .infinity)
        .padding(Spacing.card)
        .card()
    }
}
