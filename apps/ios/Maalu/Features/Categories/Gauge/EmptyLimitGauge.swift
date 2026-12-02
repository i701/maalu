import SwiftUI

/// The gauge with no recurring limit to measure against: its empty track around everything spent.
struct EmptyLimitGauge: View {
    let spent: Decimal
    let currency: String
    /// Nil for a period that is over: a limit added now would not show in it.
    let onAddLimit: (() -> Void)?
    @State private var isShown = false
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    private func rollUp() {
        withAnimation(reduceMotion ? nil : .smooth(duration: 1.8)) { isShown = true }
    }

    var body: some View {
        VStack(spacing: 12) {
            ZStack(alignment: .bottom) {
                GaugeArc(margin: LimitGauge.trackWidth / 2)
                    .stroke(Color(.tertiarySystemFill), style: StrokeStyle(lineWidth: LimitGauge.trackWidth, lineCap: .round))
                    .accessibilityHidden(true)
                VStack(spacing: 0) {
                    Text(MoneyFormat.column(isShown ? spent : 0))
                        .font(.app(.largeTitle))
                        .bold()
                        .numericFont()
                        .contentTransition(.numericText(value: NSDecimalNumber(decimal: isShown ? spent : 0).doubleValue))
                    Text("\(currency) spent in all")
                        .font(.app(.footnote))
                        .foregroundStyle(.secondary)
                }
                .lineLimit(1)
                .minimumScaleFactor(0.5)
                .frame(maxWidth: LimitGauge.width - 2 * LimitGauge.trackWidth - 24)
                .accessibilityElement(children: .ignore)
                .accessibilityLabel("\(MoneyFormat.string(spent, currency: currency)) spent in all")
            }
            .frame(width: LimitGauge.width, height: LimitGauge.width / 2 + LimitGauge.trackWidth / 2)
            Text("No recurring limit this period")
                .font(.app(.footnote))
                .foregroundStyle(.secondary)
            if let onAddLimit {
                Button("Add a Limit", action: onAddLimit)
                    .buttonStyle(.glassProminent)
            }
        }
        .onAppear(perform: rollUp)
    }
}
