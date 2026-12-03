import SwiftUI

/// A `Form` in the app's colours, as `SurfaceList` is a `List`, with its section headings and footnotes set apart (`SurfaceSections`) unless `keepsSections` asks for the sections as written, which keeps what their rows set for themselves.
struct SurfaceForm<Content: View>: View {
    private let keepsSections: Bool
    private let content: Content

    init(keepsSections: Bool = false, @ViewBuilder content: () -> Content) {
        self.keepsSections = keepsSections
        self.content = content()
    }

    var body: some View {
        Form {
            Group {
                if keepsSections {
                    content
                } else {
                    SurfaceSections { content }
                }
            }
            .foregroundStyle(Color.ink, Color.inkSecondary, Color.inkTertiary)
            .listRowBackground(Color.surface)
            // a sheet opened from a row must paint its own page
            .environment(\.hasPageBackdrop, false)
        }
        .modifier(SurfaceStyle())
    }
}
