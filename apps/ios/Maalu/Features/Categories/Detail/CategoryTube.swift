import SwiftUI

/// One period as a tube, with a warning above it when over and its month below.
struct CategoryTube: View {
    let period: CategoryPeriod
    let biggest: Decimal
    let isSelected: Bool

    private static let inset = 4.0
    private static let width = CategoryTubeHeights.fillWidth + 2 * inset

    var body: some View {
        let heights = CategoryTubeHeights(period, biggest: biggest)
        let color = period.limit.map { Color(historyStatus: $0.status) } ?? .secondary
        VStack(spacing: 8) {
            VStack(spacing: 4) {
                Spacer(minLength: 0)
                if period.limit?.status == "over" {
                    Image(systemName: BudgetStatus.systemImage("over"))
                        .font(.app(.caption))
                        .foregroundStyle(Color(historyStatus: "over"))
                }
                if heights.overflow > 0 {
                    Capsule()
                        .fill(color)
                        .frame(width: CategoryTubeHeights.fillWidth, height: heights.overflow)
                }
                ZStack(alignment: .bottom) {
                    if period.limit != nil {
                        Capsule()
                            .fill(Color(.tertiarySystemFill))
                            .frame(width: Self.width)
                    }
                    if heights.fill > 0 {
                        // the tube's inset eats into both ends, so a full one still sits inside
                        Capsule()
                            .fill(color)
                            .frame(width: CategoryTubeHeights.fillWidth, height: max(heights.fill - 2 * Self.inset, CategoryTubeHeights.fillWidth))
                            .padding(.bottom, Self.inset)
                    }
                }
                .frame(height: CategoryTubeHeights.tube, alignment: .bottom)
            }
            .frame(height: CategoryTubeHeights.tube + CategoryTubeHeights.headroom + 24)
            // named for the month the period is counted as
            Text(ISODate.date(period.id + "-01") ?? period.span.start, format: .dateTime.month(.narrow))
                .font(.app(.caption))
                .bold(isSelected)
                .foregroundStyle(isSelected ? Color.primary : Color.secondary)
                .lineLimit(1)
                .minimumScaleFactor(0.6)
                .frame(width: Self.width, height: Self.width)
                .background(isSelected ? Color(.tertiarySystemFill) : .clear, in: .circle)
        }
        .frame(maxWidth: .infinity)
        .contentShape(.rect)
    }
}
