import SwiftUI

/// A day on the strip as a tall pill; a dot marks today.
struct TimelineDayButton: View {
    let day: TimelineDay
    let isSelected: Bool
    let action: () -> Void
    @ScaledMetric(relativeTo: .subheadline) private var width = 46.0
    @ScaledMetric(relativeTo: .subheadline) private var height = 68.0

    var body: some View {
        Button(action: action) {
            VStack(spacing: 2) {
                // the first of a month names it, so a scroll through the strip says where it is
                Text(day.date, format: isMonthStart ? .dateTime.month(.abbreviated) : .dateTime.weekday(.abbreviated))
                    .font(.app(.caption2))
                    .opacity(0.7)
                Text(day.date, format: .dateTime.day())
                    .font(.app(.body).weight(isSelected ? .semibold : .regular))
                Circle()
                    .frame(width: 4, height: 4)
                    .opacity(isToday ? 1 : 0)
            }
            .lineLimit(1)
            .minimumScaleFactor(0.6)
            .foregroundStyle(isSelected ? Color.white : Color.ink)
            .frame(width: width, height: height)
            .background(isSelected ? Color.brand : Color.surface, in: .capsule)
            .shadow(color: Color.brand.opacity(isSelected ? 0.45 : 0), radius: 8, y: 3)
            .contentShape(.capsule)
        }
        .buttonStyle(.pressable)
        .accessibilityLabel(Text(day.date, format: .dateTime.weekday(.wide).day().month(.wide)))
        .accessibilityValue(isToday ? Text("Today") : Text(verbatim: ""))
        .accessibilityAddTraits(isSelected ? .isSelected : [])
    }

    private var isToday: Bool { Calendar.current.isDateInToday(day.date) }
    private var isMonthStart: Bool { Calendar.current.component(.day, from: day.date) == 1 }
}
