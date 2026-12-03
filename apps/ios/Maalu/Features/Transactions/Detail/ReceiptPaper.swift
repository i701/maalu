import SwiftUI

/// Content on a paper receipt: padded, on a sheet with a rounded top and a torn bottom edge.
struct ReceiptPaper: ViewModifier {
    @Environment(\.colorScheme) private var scheme

    func body(content: Content) -> some View {
        content
            .padding(.horizontal, Spacing.card)
            .padding(.top, Spacing.card + 4)
            .padding(.bottom, Spacing.card + 12)
            .frame(maxWidth: .infinity)
            .background {
                // the paper is only the sheet behind the text, so the text itself is not roughened
                ReceiptShape()
                    .fill(Color.surface)
                    .colorEffect(ShaderLibrary.paper(.float(scheme == .dark ? 0 : 1), .float(scheme == .dark ? 0.7 : 1)))
            }
            .shadow(color: .black.opacity(0.05), radius: 24, y: 12)
    }
}
