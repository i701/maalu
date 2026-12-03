import SwiftUI

/// Need or Want for one category. Its own choice is filled; one it takes from its parent is only tinted.
struct KindSwitch: View {
    let category: String
    let own: CategoryKind?
    let effective: CategoryKind?
    let toggle: (CategoryKind) -> Void

    var body: some View {
        HStack(spacing: 0) {
            ForEach(CategoryKind.allCases) { kind in
                let color = kind == .need ? KindShare.Kind.need.color : KindShare.Kind.want.color
                let isOwn = own == kind
                Button {
                    toggle(kind)
                } label: {
                    Text(kind.title)
                        .font(.app(.footnote))
                        .bold(isOwn)
                        .lineLimit(1)
                        .foregroundStyle(isOwn ? Color.white : Color.primary)
                        .frame(minWidth: 52, minHeight: 30)
                        .background(isOwn ? color : effective == kind ? color.opacity(0.25) : .clear, in: .capsule)
                        .contentShape(.capsule)
                }
                .buttonStyle(.pressable)
                .accessibilityLabel("\(String(localized: kind.title)), \(category)")
                .accessibilityAddTraits(effective == kind ? .isSelected : [])
            }
        }
        .padding(2)
        .background(Color(.tertiarySystemFill), in: .capsule)
        .animation(.snappy, value: effective)
        .sensoryFeedback(.selection, trigger: own)
    }
}
