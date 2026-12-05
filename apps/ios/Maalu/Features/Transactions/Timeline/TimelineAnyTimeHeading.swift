import SwiftUI

/// Over the transactions that carry no time, below the ruler.
struct TimelineAnyTimeHeading: View {
    var body: some View {
        Label {
            Text("Any time")
        } icon: {
            Image(systemName: "clock")
                .frame(width: TimelineNode.size)
        }
        .font(.app(.subheadline).weight(.semibold))
        .foregroundStyle(Color.inkSecondary)
        .accessibilityAddTraits(.isHeader)
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}
