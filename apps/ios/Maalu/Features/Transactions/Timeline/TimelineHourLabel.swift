import SwiftUI

/// The ruler's column: the hour beside its first row, blank beside the others.
struct TimelineHourLabel: View {
    let hour: Int?
    let isNow: Bool
    let isBusy: Bool

    @ScaledMetric(relativeTo: .caption2) private var width = 44.0

    var body: some View {
        Group {
            if let hour, let date = ClockTime.date("\(hour):00") {
                Text(date, format: .dateTime.hour().minute())
            } else {
                Color.clear.frame(height: 0)
            }
        }
        .font(.app(.caption2).weight(isNow || isBusy ? .semibold : .regular))
        .foregroundStyle(isNow ? Color.brand : isBusy ? Color.ink : Color.inkSecondary)
        .lineLimit(1)
        .minimumScaleFactor(0.7)
        .frame(width: width, alignment: .trailing)
        .accessibilityHidden(true)
    }
}
