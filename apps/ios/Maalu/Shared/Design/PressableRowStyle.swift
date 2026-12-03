import SwiftUI

/// A full-width row: it only dims, and the whole of it takes the tap, gaps included.
struct PressableRowStyle: ButtonStyle {
    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .contentShape(.rect)
            .modifier(PressFeedback(isPressed: configuration.isPressed, scale: 1, opacity: 0.5))
    }
}

extension ButtonStyle where Self == PressableRowStyle {
    static var pressableRow: PressableRowStyle { PressableRowStyle() }
}
