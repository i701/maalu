import SwiftUI

/// The sections of a list or form with their type set apart from the rows: a heading is a small semibold, a footnote a smaller regular, both muted. The app's body font, set at its root, otherwise draws all three alike.
/// It rebuilds each `Section`, which loses what rows set for their own look (`listRowBackground`, `listRowInsets`), editing modifiers on a `ForEach` (`onMove`) and section-wide ones (`listSectionMargins`); content that needs those stays outside it.
struct SurfaceSections<Content: View>: View {
    @ViewBuilder let content: Content

    var body: some View {
        ForEach(sections: content) { section in
            Section {
                section.content
            } header: {
                if !section.header.isEmpty {
                    section.header
                        .font(.app(.subheadline).weight(.semibold))
                        .foregroundStyle(Color.inkSecondary)
                        .textCase(nil)
                }
            } footer: {
                if !section.footer.isEmpty {
                    // muted by opacity: a `foregroundStyle` here is not honoured, the footer stays in the primary ink. A red error stays red.
                    section.footer
                        .font(.app(.footnote))
                        .opacity(0.65)
                }
            }
        }
    }
}
