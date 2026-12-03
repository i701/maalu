import SwiftUI

/// A `List` in the app's colours: its rows are `Color.surface` with the blue ink levels, on `Color.page`. A row that names its own `listRowBackground` keeps it.
/// Section headings and footnotes are set apart (`SurfaceSections`) unless `keepsSections` asks for the sections as written.
struct SurfaceList<Content: View>: View {
    private let keepsSections: Bool
    private let content: Content

    init(keepsSections: Bool = false, @ViewBuilder content: () -> Content) {
        self.keepsSections = keepsSections
        self.content = content()
    }

    var body: some View {
        List {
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

extension SurfaceList {
    init<Data: RandomAccessCollection, Row: View>(_ data: Data, @ViewBuilder row: @escaping (Data.Element) -> Row)
        where Data.Element: Identifiable, Content == ForEach<Data, Data.Element.ID, Row> {
        self.init { ForEach(data, content: row) }
    }
}
