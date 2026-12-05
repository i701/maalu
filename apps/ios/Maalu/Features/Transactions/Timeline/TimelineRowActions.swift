import SwiftUI

/// Tap to open, press and hold to pick, for pointer and VoiceOver alike.
struct TimelineRowActions: ViewModifier {
    let transaction: Transaction
    let isSelected: Bool
    let onTap: (Transaction) -> Void
    let onHold: (Transaction) -> Void

    func body(content: Content) -> some View {
        content
            .contentShape(.rect)
            .modifier(PressableTap(onTap: { onTap(transaction) }, onHold: { onHold(transaction) }))
            .accessibilityAddTraits(isSelected ? [.isButton, .isSelected] : .isButton)
            .accessibilityAction(named: "Select") { onHold(transaction) }
    }
}
