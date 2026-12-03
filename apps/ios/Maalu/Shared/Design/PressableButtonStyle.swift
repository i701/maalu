import SwiftUI

/// A tile, chip or pill that gives under the finger.
struct PressableButtonStyle: ButtonStyle {
    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .modifier(PressFeedback(isPressed: configuration.isPressed, scale: 0.96, opacity: 0.85))
    }
}

extension ButtonStyle where Self == PressableButtonStyle {
    static var pressable: PressableButtonStyle { PressableButtonStyle() }
}
