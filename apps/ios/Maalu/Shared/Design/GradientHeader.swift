import SwiftUI

extension View {
    /// The app's header backdrop: slowly drifting, grainy pools of sky blue in light mode and midnight blue in dark mode (the logo's colours; `HeaderBackdrop`, with the `grain` Metal shader), at the top of the page and fading downward into the page's own colour, so a white card on it has something to stand against.
    /// `accent` is kept so callers still say which screen they are, but it no longer tints the backdrop; it colours buttons and forms through `accentTint`. `height` is how tall the wash is (shorter fades to the page sooner, as on the transaction form, where the type bar sits on the pale end). `base` is the page's own colour; it fills the whole page, so the fade ends in exactly what is below it.
    /// Put it on a list or scroll view, which must not draw its own background.
    func gradientHeader(_ accent: Color = .brand, base: Color = .page, height: CGFloat = 250, blursTopBar: Bool = true) -> some View {
        environment(\.hasPageBackdrop, true)
            .scrollContentBackground(.hidden)
            // rows blur away under the top and bottom bars; left to itself, iOS 27 cuts them off at a hard edge
            .scrollEdgeEffectStyle(.soft, for: .all)
            .topBarBlur(isOn: blursTopBar)
            .background(alignment: .top) {
                HeaderBackdrop()
                    .frame(height: height)
                    .frame(maxWidth: .infinity)
                    .mask(LinearGradient(stops: [.init(color: .black, location: 0), .init(color: .black, location: 0.5), .init(color: .black.opacity(0.45), location: 0.8), .init(color: .clear, location: 1)], startPoint: .top, endPoint: .bottom))
                    .ignoresSafeArea()
                    .accessibilityHidden(true)
            }
            .background { base.ignoresSafeArea() }
    }
}
