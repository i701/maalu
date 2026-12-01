import SwiftUI

extension View {
    /// The dates a screen shows, under its title, which stays on the left once collapsed.
    /// The editor role is what leads the title; by itself iOS centres it wherever there is room.
    func datedTitle(_ dates: Text) -> some View {
        navigationSubtitle(dates)
            .toolbarRole(.editor)
    }

    func datedTitle(_ dates: String) -> some View {
        datedTitle(Text(dates))
    }
}
