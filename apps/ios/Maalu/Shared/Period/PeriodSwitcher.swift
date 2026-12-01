import SwiftUI

struct PeriodSwitcher: View {
    let canGoBack: Bool
    let canGoForward: Bool
    let previous: () -> Void
    let next: () -> Void

    var body: some View {
        ControlGroup {
            Button("Previous period", systemImage: "chevron.left", action: previous)
                .disabled(!canGoBack)
            Button("Next period", systemImage: "chevron.right", action: next)
                .disabled(!canGoForward)
        }
    }
}
