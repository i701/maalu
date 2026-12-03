import SwiftUI

/// A band of blur that fades out toward the content, for the top or bottom edge of a scrolling container: a material masked by a gradient, so what scrolls under it dissolves into blur instead of being cut off. SwiftUI's own scroll edge effect only reaches the scroll view a bar sits on, which is not the vertical form inside the horizontal pages.
struct EdgeBlur: View {
    let edge: VerticalEdge
    let height: CGFloat
    /// How much of the band, from the edge, is at full strength before it starts to fade.
    var solidShare = 0.0
    /// The blue washed over the blur, which alone is grey: the colour of what is behind the band.
    var tint = Color.edgeTint

    var body: some View {
        Rectangle()
            .fill(.ultraThinMaterial)
            .overlay(tint.opacity(0.78))
            .mask(
                LinearGradient(
                    stops: [.init(color: .black, location: 0), .init(color: .black, location: solidShare), .init(color: .clear, location: 1)],
                    startPoint: edge == .top ? .top : .bottom,
                    endPoint: edge == .top ? .bottom : .top
                )
            )
            .frame(height: height)
            .allowsHitTesting(false)
    }
}
