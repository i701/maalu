import SwiftUI

/// A half-circle meter of the per-period limits: a coloured piece per spender, inset in the track, around what is left. Tap a piece to read it.
struct LimitGauge: View {
    let budget: Budget
    @State private var heldID: String?
    /// 0 to 1 as the pieces sweep in when the gauge appears.
    @State private var sweep = 0.0
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    static let width = 280.0
    nonisolated static let trackWidth = 34.0
    static let pieceWidth = 20.0
    private static let gap = 3.0

    var body: some View {
        let segments = LimitGaugeSegment.segments(from: budget.lines)
        let spent = Money.decimal(budget.totals.activity) ?? 0
        let left = Money.decimal(budget.totals.available) ?? 0
        let spans = LimitGaugeSegment.spans(segments, total: spent + left)
        let held = segments.first { $0.id == heldID }
        let margin = Self.trackWidth / 2
        ZStack(alignment: .bottom) {
            GaugeArc(margin: margin)
                .stroke(Color(.tertiarySystemFill), style: StrokeStyle(lineWidth: Self.trackWidth, lineCap: .round))
                .accessibilityHidden(true)
            ZStack {
                ForEach(Array(zip(segments, spans).enumerated()), id: \.element.0.id) { rank, piece in
                    let (segment, span) = piece
                    let arc = GaugeArc(span: Self.inset(span), margin: margin)
                    Button {
                        heldID = heldID == segment.id ? nil : segment.id
                    } label: {
                        arc.stroke(GaugePalette.color(rank), style: StrokeStyle(lineWidth: Self.pieceWidth, lineCap: .round))
                            .contentShape(arc.stroke(style: StrokeStyle(lineWidth: Self.trackWidth, lineCap: .round)))
                    }
                    .buttonStyle(.plain)
                    .opacity(held == nil || held == segment ? 1 : 0.35)
                    .accessibilityLabel("\(segment.name), \(MoneyFormat.string(segment.amount, currency: budget.currency)) spent")
                }
            }
            // revealed from the left as it appears
            .mask {
                GaugeArc(span: 0...sweep, margin: margin)
                    .stroke(style: StrokeStyle(lineWidth: Self.trackWidth, lineCap: .round))
            }
            LimitGaugeReading(held: held, left: left, limit: spent + left, currency: budget.currency, isShown: sweep > 0)
                .frame(maxWidth: Self.width - 2 * Self.trackWidth - 24)
                .allowsHitTesting(false)
        }
        .frame(width: Self.width, height: Self.width / 2 + margin)
        .animation(.snappy, value: heldID)
        // and from one period's pieces to the next
        .animation(reduceMotion ? nil : .smooth, value: spans)
        .onAppear(perform: sweepIn)
    }

    private func sweepIn() {
        withAnimation(reduceMotion ? nil : .smooth(duration: 1.8)) { sweep = 1 }
    }

    /// Pulls a piece in from its neighbours by the width of its round ends; the two ends of the gauge stay put, level with the track's.
    static func inset(_ span: ClosedRange<Double>) -> ClosedRange<Double> {
        let length = Double.pi * (width - trackWidth) / 2
        let end = (pieceWidth + gap) / 2 / length
        let low = span.lowerBound + (span.lowerBound > 0 ? end : 0)
        let high = span.upperBound - (span.upperBound < 1 ? end : 0)
        // too small for its own ends: a dot in its middle
        let middle = (span.lowerBound + span.upperBound) / 2
        return low < high ? low...high : middle...middle
    }
}
