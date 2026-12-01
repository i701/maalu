import SwiftUI

struct DashboardPartialRow: View {
    let retry: () -> Void

    var body: some View {
        VStack {
            Label("Part of the dashboard couldn't load.", systemImage: "exclamationmark.triangle")
                .foregroundStyle(.secondary)
            Button("Try again", action: retry)
        }
        .font(.subheadline)
        .frame(maxWidth: .infinity)
    }
}
