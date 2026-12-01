import SwiftUI

extension View {
    /// Calls `action` when this row comes to lie across the line where the top bar ends, `line` points down the screen.
    /// Only a row on screen can, so it works in a list that makes its rows lazily.
    func onCrossingTopBar(at line: CGFloat, perform action: @escaping () -> Void) -> some View {
        onGeometryChange(for: Bool.self) { proxy in
            let frame = proxy.frame(in: .global)
            return frame.minY <= line && frame.maxY > line
        } action: { isCrossing in
            if isCrossing { action() }
        }
    }
}
