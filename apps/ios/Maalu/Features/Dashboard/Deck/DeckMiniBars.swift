import Charts
import SwiftUI

/// A small bar chart for the space beside a donut and its legend: bars with a one-letter label under each, the highlighted one solid and the others faded, in the ink of the section around it. The layout follows a reference analytics screen.
struct DeckMiniBars: View {
    let bars: [MiniBar]
    @Environment(\.deckInk) private var ink
    @State private var isShown = false

    /// A bar with nothing in it still shows as a short stub, so a month without data reads as empty and not as a gap in the chart.
    private var stub: Double { (bars.map(\.value).max() ?? 0) * 0.06 }

    var body: some View {
        Chart(bars) { bar in
            BarMark(x: .value("Label", bar.label), y: .value("Value", isShown ? (bar.value == 0 ? stub : bar.value) : 0), width: .fixed(14))
                .foregroundStyle(ink.opacity(bar.isHighlighted ? 1 : bar.value == 0 ? 0.16 : 0.28))
                .cornerRadius(7)
        }
        .chartYAxis(.hidden)
        .chartXAxis {
            AxisMarks { _ in
                AxisValueLabel().font(.app(.caption2)).foregroundStyle(ink.opacity(0.7))
            }
        }
        .chartYScale(domain: .automatic(includesZero: true))
        .revealOnAppear($isShown)
        .accessibilityHidden(true)
    }
}
