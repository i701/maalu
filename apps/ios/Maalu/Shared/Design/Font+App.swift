import CoreText
import SwiftUI
import UIKit

/// The app's typeface: Sora, the face the web uses, at the sizes of the system's text styles, so Dynamic Type still scales it.
/// `isSora` is the one switch; with it off every style is the system's again.
enum AppFont {
    static let isSora = true

    private static let family = "Sora"
    private static let file = "Sora-VariableFont_wght"

    /// Makes the bundled face available to SwiftUI. Called once, at launch.
    static func register() {
        guard let url = Bundle.main.url(forResource: file, withExtension: "ttf") else { return }
        CTFontManagerRegisterFontsForURL(url as CFURL, .process, nil)
    }

    /// The one place the app touches UIKit: SwiftUI has no way to give a navigation title a typeface, so the bars' own title attributes take it (large titles bold at the system's size, the small title semibold), scaled with Dynamic Type. A title's subtitle stays the system's.
    @MainActor static func styleNavigationBars() {
        guard isSora else { return }
        func face(_ style: UIFont.TextStyle, size: CGFloat, weight: UIFont.Weight) -> UIFont {
            let descriptor = UIFontDescriptor(fontAttributes: [.family: family, .traits: [UIFontDescriptor.TraitKey.weight: weight]])
            return UIFontMetrics(forTextStyle: style).scaledFont(for: UIFont(descriptor: descriptor, size: size))
        }
        let ink = UIColor(named: "Ink") ?? .label
        // large type is tracked tighter, or Sora's wide letters drift apart
        UINavigationBar.appearance().largeTitleTextAttributes = [.font: face(.largeTitle, size: 34, weight: .bold), .foregroundColor: ink, .kern: -0.7]
        UINavigationBar.appearance().titleTextAttributes = [.font: face(.headline, size: 17, weight: .semibold), .foregroundColor: ink]
    }

    static func size(of style: Font.TextStyle) -> CGFloat {
        switch style {
        case .largeTitle: 34
        case .title: 28
        case .title2: 22
        case .title3: 20
        case .headline, .body: 17
        case .callout: 16
        case .subheadline: 15
        case .footnote: 13
        case .caption: 12
        case .caption2: 11
        @unknown default: 17
        }
    }
}

extension Font {
    /// A text style in the app's typeface; a headline is semibold, as the system's is.
    static func app(_ style: Font.TextStyle) -> Font {
        guard AppFont.isSora else { return .system(style) }
        let font = Font.custom("Sora", size: AppFont.size(of: style), relativeTo: style)
        return style == .headline ? font.weight(.semibold) : font
    }
}
