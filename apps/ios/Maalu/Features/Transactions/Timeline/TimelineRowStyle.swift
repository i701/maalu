import SwiftUI

/// A list row that draws nothing of its own, so the thread runs unbroken.
struct TimelineRowStyle: ViewModifier {
    func body(content: Content) -> some View {
        content
            .listRowInsets(EdgeInsets(top: 0, leading: Spacing.screen, bottom: 0, trailing: Spacing.screen))
            .listRowBackground(Color.clear)
            .listRowSeparator(.hidden)
    }
}
