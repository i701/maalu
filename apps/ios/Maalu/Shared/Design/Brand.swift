import SwiftUI

extension Color {
    /// The app's one accent, a vivid blue, for primary actions and key highlights. Never for large backgrounds or body text.
    static let brand = Color(red: 0x43 / 255, green: 0x7C / 255, blue: 0xEF / 255)
    /// Text: a soft slate in light mode instead of the system's pure black, a pale blue-white in dark mode. The three levels are the app's default (`MaaluApp`), so `.secondary` and `.tertiary` text is a blue in dark mode.
    static let ink = Color("Ink")
    static let inkSecondary = Color("InkSecondary")
    static let inkTertiary = Color("InkTertiary")
    /// The page and what sits on it: the system's grouped colours in light mode, deep navy and a step above it in dark mode.
    /// The blue washed over a blurred edge: `headerTint` under the top bar, where the header's colour is, `edgeTint` where the page is.
    static let headerTint = Color("HeaderTint")
    static let edgeTint = Color("EdgeTint")
    static let page = Color("Page")
    static let surface = Color("Surface")
    /// Money coming in and good news.
    static let success = Color(red: 0x00, green: 0x8A / 255, blue: 0x33 / 255)
}

/// The corner radii of the design: a big card, a tile or chip.
enum Radius {
    static let card: CGFloat = 26
    static let tile: CGFloat = 16
}

/// Horizontal spacing: the page's edge, and how far a card's content sits inside the card. Text on the page lines up with a card's content.
enum Spacing {
    static let screen: CGFloat = 16
    static let card: CGFloat = 18
}
