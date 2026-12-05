import CoreText
import SwiftUI
import UIKit

/// The app's typeface: Sora, the face the web uses, at the sizes of the system's text styles, so Dynamic Type still scales it.
/// `isSora` is the one switch; with it off every style is the system's again.
enum AppFont {
    static let isSora = true

    private static let family = "Sora"
    /// The variable font has no Medium instance, so without the static one `.medium` draws as semibold.
    private static let files = ["Sora-VariableFont_wght", "Sora-Medium"]

    /// Makes the bundled faces available to SwiftUI. Called once, at launch.
    static func register() {
        for file in files {
            guard let url = Bundle.main.url(forResource: file, withExtension: "ttf") else { continue }
            CTFontManagerRegisterFontsForURL(url as CFURL, .process, nil)
        }
    }

    /// The one place the app touches UIKit, for what SwiftUI cannot reach: segmented controls take the ink instead of the system's pure black, and navigation titles take the typeface (large titles semibold at the system's size, the small title medium), scaled with Dynamic Type. A title's subtitle stays the system's.
    @MainActor static func styleSystemBars() {
        let ink = UIColor(named: "Ink") ?? .label
        UISegmentedControl.appearance().setTitleTextAttributes([.foregroundColor: ink], for: .normal)
        guard isSora else { return }
        func face(_ style: UIFont.TextStyle, size: CGFloat, weight: UIFont.Weight) -> UIFont {
            let descriptor = UIFontDescriptor(fontAttributes: [.family: family, .traits: [UIFontDescriptor.TraitKey.weight: weight]])
            return UIFontMetrics(forTextStyle: style).scaledFont(for: UIFont(descriptor: descriptor, size: size))
        }
        // large type is tracked tighter, or Sora's wide letters drift apart
        UINavigationBar.appearance().largeTitleTextAttributes = [.font: face(.largeTitle, size: 34, weight: .semibold), .foregroundColor: ink, .kern: -0.7]
        UINavigationBar.appearance().titleTextAttributes = [.font: face(.headline, size: 17, weight: .medium), .foregroundColor: ink]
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

/// The weights that carry a role; large screen titles are semibold, section headings semibold (`SurfaceSections`, `SectionTitle`) and everything else regular.
extension Font.Weight {
    /// The one headline figure of a screen or card, and a typed amount.
    static let figure = Font.Weight.bold
    /// A name you pick or scan for: an account, a person's rule, a device.
    static let name = Font.Weight.medium
    /// A large number with nothing in it yet.
    static let quiet = Font.Weight.light
}

extension Font {
    /// A text style in the app's typeface; a headline is semibold, as the system's is.
    static func app(_ style: Font.TextStyle) -> Font {
        guard AppFont.isSora else { return .system(style) }
        let font = Font.custom("Sora", size: AppFont.size(of: style), relativeTo: style)
        return style == .headline ? font.weight(.semibold) : font
    }
}
