import SwiftUI

/// The gauge while the period loads: its track and blank lines, the size of what replaces them, so nothing jumps.
struct LimitGaugeSkeleton: View {
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        VStack(spacing: 12) {
            ZStack(alignment: .bottom) {
                GaugeArc(margin: LimitGauge.trackWidth / 2)
                    .stroke(Color(.tertiarySystemFill), style: StrokeStyle(lineWidth: LimitGauge.trackWidth, lineCap: .round))
                VStack(spacing: 0) {
                    Text(verbatim: "0,000")
                        .font(.app(.largeTitle))
                        .bold()
                    Text(verbatim: "MVR left of 0,000")
                        .font(.app(.footnote))
                }
            }
            .frame(width: LimitGauge.width, height: LimitGauge.width / 2 + LimitGauge.trackWidth / 2)
            Text(verbatim: "MVR 0,000.00 spent in all")
                .font(.app(.footnote))
        }
        .redacted(reason: .placeholder)
        .phaseAnimator([1, 0.45]) { content, opacity in
            content.opacity(reduceMotion ? 1 : opacity)
        } animation: { _ in
            .easeInOut(duration: 0.8)
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("Loading")
    }
}
