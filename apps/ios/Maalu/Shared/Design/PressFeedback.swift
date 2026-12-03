import SwiftUI

/// How anything pressable answers a finger: it dims as the finger lands, and a free-standing shape also shrinks a little; letting go is a touch slower than pressing. With Reduce Motion only the dimming happens.
struct PressFeedback: ViewModifier {
    let isPressed: Bool
    /// The size while pressed; 1 for a row, which is too wide and too often pressed to move.
    let scale: CGFloat
    let opacity: Double
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    func body(content: Content) -> some View {
        content
            .scaleEffect(isPressed && !reduceMotion ? scale : 1)
            .opacity(isPressed ? opacity : 1)
            .animation(.easeOut(duration: isPressed ? 0.1 : 0.2), value: isPressed)
    }
}
