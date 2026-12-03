import SwiftUI

/// A `Form` in the app's colours, as `SurfaceList` is a `List`, with its section headings and footnotes set apart (`SurfaceSections`).
struct SurfaceForm<Content: View>: View {
    @ViewBuilder let content: Content

    var body: some View {
        Form {
            SurfaceSections { content }
                .foregroundStyle(Color.ink, Color.inkSecondary, Color.inkTertiary)
                .listRowBackground(Color.surface)
                // a sheet opened from a row must paint its own page
                .environment(\.hasPageBackdrop, false)
        }
        .modifier(SurfaceStyle())
    }
}
