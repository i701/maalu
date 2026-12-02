import SwiftUI

/// Figures in the app's typeface (Sora; the system's rounded design with it switched off) at the surrounding text style, which is read off the app's own text styles (`Font.app`), so Dynamic Type still scales
/// them, with tabular digits. Headline figures are Medium and tracked tighter (as the web's figures, -0.03em).
struct NumericFont: ViewModifier {
    @Environment(\.font) private var font

    func body(content: Content) -> some View {
        let (size, style, weight, tracking) = metrics
        content
            .font((AppFont.isSora ? Font.app(style) : Font.system(style, design: .rounded)).weight(weight))
            .monospacedDigit()
            .tracking(size * tracking)
    }

    /// The system text styles' sizes at the default Dynamic Type setting, and the tracking in ems.
    private var metrics: (CGFloat, Font.TextStyle, Font.Weight, CGFloat) {
        switch font {
        case Font.app(.largeTitle): (34, .largeTitle, .medium, -0.03)
        case Font.app(.title): (28, .title, .medium, -0.03)
        case Font.app(.title2): (22, .title2, .regular, -0.02)
        case Font.app(.title3): (20, .title3, .regular, -0.02)
        case Font.app(.headline): (17, .headline, .semibold, 0)
        case Font.app(.callout): (16, .callout, .regular, 0)
        case Font.app(.subheadline): (15, .subheadline, .regular, 0)
        case Font.app(.footnote): (13, .footnote, .regular, 0)
        case Font.app(.caption): (12, .caption, .regular, 0)
        case Font.app(.caption2): (11, .caption2, .regular, 0)
        default: (17, .body, .regular, 0)
        }
    }
}

extension View {
    func numericFont() -> some View {
        modifier(NumericFont())
    }
}
