import SwiftUI

struct DashboardPartialRow: View {
    let retry: () -> Void

    var body: some View {
        WarningBanner(message: String(localized: "Part of the dashboard couldn't load."), action: ("Retry", retry))
    }
}
