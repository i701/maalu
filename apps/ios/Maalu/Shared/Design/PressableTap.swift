import SwiftUI

/// Tap and press-and-hold on a row that cannot be a `Button` because it does both, with the feedback `pressableRow` gives.
struct PressableTap: ViewModifier {
    let onTap: () -> Void
    let onHold: () -> Void
    @State private var isPressed = false

    func body(content: Content) -> some View {
        content
            .modifier(PressFeedback(isPressed: isPressed, scale: 1, opacity: 0.5))
            .onTapGesture(perform: onTap)
            .onLongPressGesture(perform: onHold) { isPressed = $0 }
    }
}
