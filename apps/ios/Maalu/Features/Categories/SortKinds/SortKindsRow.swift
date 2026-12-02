import SwiftUI

struct SortKindsRow: View {
    let row: CategoryTreeRow
    let model: SortKindsModel
    @ScaledMetric private var childIndent = 20.0
    @Environment(\.dynamicTypeSize) private var typeSize

    var body: some View {
        let category = row.category
        let own = model.choice(for: category.id)?.kind
        let effective = model.effectiveKind(of: category.id)
        let layout = typeSize.isAccessibilitySize ? AnyLayout(VStackLayout(alignment: .leading)) : AnyLayout(HStackLayout(spacing: 8))
        layout {
            HStack(spacing: 8) {
                Circle()
                    .fill(Color(accent: category.color))
                    .frame(width: 8, height: 8)
                    .accessibilityHidden(true)
                VStack(alignment: .leading) {
                    Text(category.name)
                        .lineLimit(typeSize.isAccessibilitySize ? nil : 1)
                    if own == nil, effective != nil, let parent = category.parent {
                        Text("Same as \(parent)")
                            .font(.app(.caption))
                            .foregroundStyle(.secondary)
                    }
                }
            }
            .padding(.leading, row.isChild ? childIndent : 0)
            .frame(maxWidth: .infinity, alignment: .leading)
            KindSwitch(category: category.name, own: own, effective: effective) { model.toggle($0, for: category.id) }
        }
        .font(.app(.subheadline))
        .frame(minHeight: 36)
    }
}
