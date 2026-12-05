import SwiftUI

/// A `List` in the app's colours: the blue ink levels on `Color.page`, with its rows filled and its section headings and footnotes set apart by `SurfaceSections`.
/// `keepsSections` asks for the sections as written: each row there names its own `listRowBackground`, or sits in a `SurfaceSections` of its own.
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
