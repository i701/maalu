import SwiftUI

/// A share as a bar whose fill sits inset in a paler track, the way the category tubes do; the tint is the surrounding `.tint`.
struct InsetBar: View {
    /// 0 to 1.
    let value: Double

    private static let inset: CGFloat = 3

    var body: some View {
        GeometryReader { proxy in
            ZStack(alignment: .leading) {
                Capsule().fill(.tint.opacity(0.16))
                Capsule().fill(.tint)
                    .frame(width: fillWidth(in: proxy.size.width - 2 * Self.inset))
                    .padding(Self.inset)
            }
        }
        .frame(height: 14)
        .accessibilityElement(children: .ignore)
    }

    /// Anything above nothing shows at least a dot, so a small amount is not invisible.
    private func fillWidth(in width: CGFloat) -> CGFloat {
        let share = min(max(value, 0), 1)
        return share == 0 ? 0 : max(8, width * share)
    }
}
