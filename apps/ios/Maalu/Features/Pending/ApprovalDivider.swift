import SwiftUI

/// Parts one request from the one before: a faint wave either side of when it was asked, as a chat marks a new day.
struct ApprovalDivider: View {
    let title: String

    var body: some View {
        HStack(spacing: 12) {
            WaveLine().faint()
            Text(title)
                .font(.app(.footnote))
                .foregroundStyle(Color.inkSecondary)
                .fixedSize(horizontal: false, vertical: true)
                .layoutPriority(1)
            WaveLine().faint()
        }
        .padding(.vertical, 4)
    }
}
