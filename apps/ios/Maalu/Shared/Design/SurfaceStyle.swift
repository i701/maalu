import SwiftUI

extension EnvironmentValues {
    /// Set by `gradientHeader`: the screen already draws its page, with the wash on it.
    @Entry var hasPageBackdrop = false
}

/// What `SurfaceList` and `SurfaceForm` share: the page behind them where nothing else draws it (a sheet), so the rows never sit on the system's grey.
struct SurfaceStyle: ViewModifier {
    @Environment(\.hasPageBackdrop) private var hasBackdrop

    func body(content: Content) -> some View {
        content
            // hidden here too: a form inside the transaction form's paging scroll view did not take it from the header, and showed the system's grey
            .scrollContentBackground(.hidden)
            .background {
                if !hasBackdrop { Color.page.ignoresSafeArea() }
            }
    }
}
