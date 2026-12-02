import SwiftUI

/// The period's spending on the half-circle gauge: needs, wants and not sorted, with the needs share in the middle.
struct KindSplitGauge: View {
    /// Nil when nothing was spent.
    let shares: [KindShare]?

    var body: some View {
        let margin = LimitGauge.trackWidth / 2
        let pieces = (shares ?? []).filter { $0.share > 0 }
        let segments = pieces.map { LimitGaugeSegment(id: $0.kind.rawValue, name: String(localized: $0.kind.title), amount: max($0.total, 0)) }
        let spans = LimitGaugeSegment.spans(segments, total: 0)
        VStack(spacing: 10) {
            ZStack(alignment: .bottom) {
                GaugeArc(margin: margin)
                    .stroke(Color(.tertiarySystemFill), style: StrokeStyle(lineWidth: LimitGauge.trackWidth, lineCap: .round))
                ForEach(Array(zip(pieces, spans)), id: \.0.id) { piece, span in
                    GaugeArc(span: LimitGauge.inset(span), margin: margin)
                        .stroke(piece.kind.color, style: StrokeStyle(lineWidth: LimitGauge.pieceWidth, lineCap: .round))
                }
                VStack(spacing: 0) {
                    if let needs = shares?.first(where: { $0.kind == .need }) {
                        Text(needs.share, format: .percent.precision(.fractionLength(0)))
                            .font(.app(.largeTitle))
                            .bold()
                            .numericFont()
                            .contentTransition(.numericText())
                        Text("needs")
                    } else {
                        Text("No spending this period")
                    }
                }
                .font(.app(.footnote))
                .foregroundStyle(.primary)
            }
            .frame(width: LimitGauge.width, height: LimitGauge.width / 2 + margin)
            .accessibilityHidden(true)
            if let shares {
                HStack(spacing: 14) {
                    ForEach(shares) { share in
                        HStack(spacing: 5) {
                            Circle()
                                .fill(share.kind.color)
                                .frame(width: 8, height: 8)
                            Text("\(Text(share.kind.title)) \(share.share, format: .percent.precision(.fractionLength(0)))")
                        }
                    }
                }
                .font(.app(.footnote))
                .foregroundStyle(.secondary)
                .accessibilityElement(children: .combine)
            }
        }
        .animation(.snappy, value: shares?.map(\.share))
    }
}
