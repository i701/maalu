import SwiftUI

extension View {
    /// Extra blur under the top bar, reaching a little below it, once content has scrolled there: the system's soft edge alone leaves the title hard to read over rows.
    func topBarBlur(isOn: Bool = true) -> some View {
        modifier(TopBarBlur(isOn: isOn))
    }
}

private struct TopBarBlur: ViewModifier {
    let isOn: Bool
    /// Off at the top, so it never lies over a large title.
    @State private var isScrolled = false

    func body(content: Content) -> some View {
        content
            .onScrollGeometryChange(for: Bool.self) { $0.contentOffset.y + $0.contentInsets.top > 24 } action: { isScrolled = $1 }
            .overlay(alignment: .top) {
                GeometryReader { proxy in
                    EdgeBlur(edge: .top, height: proxy.safeAreaInsets.top + 32, solidShare: 0.6, tint: .headerTint)
                        .offset(y: -proxy.safeAreaInsets.top)
                }
                .opacity(isOn && isScrolled ? 1 : 0)
                .animation(.easeOut(duration: 0.2), value: isScrolled)
                .allowsHitTesting(false)
                .accessibilityHidden(true)
            }
    }
}
