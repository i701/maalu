import SwiftUI

/// A choice of a few ranges (30 days, 90 days, 1 year) on a grey track, with a white thumb that slides to the chosen one.
struct RangeTrack<Value: Hashable>: View {
    let title: LocalizedStringKey
    let options: [Value]
    @Binding var selection: Value
    let label: (Value) -> String
    @Namespace private var thumb
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        HStack(spacing: 0) {
            ForEach(options, id: \.self) { option in
                Button { select(option) } label: {
                    Text(label(option))
                        .font(.app(.subheadline).weight(option == selection ? .semibold : .regular))
                        .foregroundStyle(option == selection ? .primary : .secondary)
                        .lineLimit(1)
                        .minimumScaleFactor(0.8)
                        .frame(maxWidth: .infinity, minHeight: 34)
                        .background {
                            if option == selection {
                                Capsule()
                                    .fill(Color(.secondarySystemGroupedBackground))
                                    .shadow(color: .black.opacity(0.08), radius: 6, y: 2)
                                    .matchedGeometryEffect(id: "thumb", in: thumb)
                            }
                        }
                }
                .buttonStyle(.plain)
                .accessibilityAddTraits(option == selection ? .isSelected : [])
            }
        }
        .padding(3)
        .background(Color(.tertiarySystemFill), in: .capsule)
        .accessibilityElement(children: .contain)
        .accessibilityLabel(title)
    }

    private func select(_ option: Value) {
        withAnimation(reduceMotion ? nil : .snappy(duration: 0.3)) { selection = option }
    }
}
