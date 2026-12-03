import SwiftUI

extension ContainerValues {
    /// The insets of a section's rows, for a section inside `SurfaceSections`, which loses a `listRowInsets` set on the row itself: `EdgeInsets()` for a map that fills its card.
    @Entry var sectionRowInsets: EdgeInsets?
    /// Rows with no card behind them, for the same reason a section's value and not a `listRowBackground` on the row.
    @Entry var hasBareRows: Bool = false
}

extension View {
    /// A section heading's type. `SurfaceSections` applies it; a section in a list that keeps its sections as written applies it itself.
    func sectionHeading() -> some View {
        font(.app(.subheadline).weight(.semibold))
            .foregroundStyle(Color.inkSecondary)
            .textCase(nil)
    }

    /// A section footnote's type, applied the same way.
    func sectionFootnote() -> some View {
        // muted by opacity: a `foregroundStyle` on a rebuilt footer is not honoured. A red error stays red.
        font(.app(.footnote))
            .opacity(0.65)
    }
}

/// The sections of a list or form with their type set apart from the rows: a heading is a small semibold, a footnote a smaller regular, both muted. The app's body font, set at its root, otherwise draws all three alike.
/// It rebuilds each `Section`, which loses what rows set for their own look (`listRowBackground`, `listRowInsets`: name them as the section's `sectionRowInsets` and `hasBareRows` instead), editing modifiers on a `ForEach` (`onMove`) and section-wide ones (`listSectionMargins`); content that needs those stays outside it.
struct SurfaceSections<Content: View>: View {
    @ViewBuilder let content: Content

    var body: some View {
        ForEach(sections: content) { section in
            Section {
                if section.containerValues.hasBareRows {
                    section.content
                        .listRowInsets(section.containerValues.sectionRowInsets)
                        .listRowBackground(Color.clear)
                } else {
                    section.content
                        .listRowInsets(section.containerValues.sectionRowInsets)
                }
            } header: {
                if !section.header.isEmpty {
                    section.header.sectionHeading()
                }
            } footer: {
                if !section.footer.isEmpty {
                    section.footer.sectionFootnote()
                }
            }
        }
    }
}
