import SwiftUI

/// The half-circle colour picker, shaped like the limit gauge: tap a piece or slide along the arc. Every piece is faded except the chosen one, which is also longer; none is chosen while the colour is automatic.
struct ColorDial: View {
    /// The API's accent names, in the order drawn.
    nonisolated static let names = ["blue", "green", "orange", "violet", "pink", "amber", "lime", "slate"]

    /// Nil is automatic.
    @Binding var selection: String?

    private static let pieceWidth = 16.0
    private static let gap = 5.0
    /// How many pieces' room the chosen one takes.
    nonisolated private static let chosenShare = 2.5

    var body: some View {
        let margin = LimitGauge.trackWidth / 2
        let size = CGSize(width: LimitGauge.width, height: LimitGauge.width / 2 + margin)
        ZStack {
            GaugeArc(margin: margin)
                .stroke(Color(.tertiarySystemFill), style: StrokeStyle(lineWidth: LimitGauge.trackWidth, lineCap: .round))
            let slots = Self.slots(chosen: chosen)
            ForEach(Array(Self.names.enumerated()), id: \.element) { index, name in
                GaugeArc(span: Self.inset(slots[index]), margin: margin)
                    .stroke(Color(accent: name), style: StrokeStyle(lineWidth: Self.pieceWidth, lineCap: .round))
                    .opacity(chosen == index ? 1 : 0.35)
            }
        }
        .frame(width: size.width, height: size.height)
        // only the arc takes the finger, so what sits inside it stays usable
        .contentShape(GaugeArc(margin: margin).stroke(style: StrokeStyle(lineWidth: 44, lineCap: .round)))
        .gesture(DragGesture(minimumDistance: 0).onChanged { choose(at: $0.location, in: size) })
        .animation(.snappy, value: selection)
        .sensoryFeedback(.selection, trigger: selection)
        .accessibilityRepresentation {
            Picker("Colour", selection: $selection) {
                ForEach(Self.names, id: \.self) { Text($0).tag(Optional($0)) }
            }
        }
    }

    private var chosen: Int? { selection.flatMap { Self.names.firstIndex(of: $0) } }

    private func choose(at point: CGPoint, in size: CGSize) {
        selection = Self.names[Self.index(at: point, in: size, chosen: chosen)]
    }

    /// The piece under a point, by its angle from the arc's centre; below the ends counts as the nearer end.
    /// A piece just chosen grows around the point that chose it, so a still finger never flickers between two.
    nonisolated static func index(at point: CGPoint, in size: CGSize, chosen: Int?) -> Int {
        let across = point.x - size.width / 2
        let up = max(size.height - LimitGauge.trackWidth / 2 - point.y, 0)
        let fraction = 1 - atan2(up, across) / .pi
        return slots(chosen: chosen).firstIndex { fraction < $0.upperBound } ?? names.count - 1
    }

    /// Each piece's stretch of the arc, 0 to 1. Plain maths, so it must not be tied to the main actor as the view is: the tests call it off it.
    nonisolated static func slots(chosen: Int?) -> [ClosedRange<Double>] {
        let shares = names.indices.map { $0 == chosen ? chosenShare : 1 }
        let whole = shares.reduce(0, +)
        var before = 0.0
        return shares.map { share in
            defer { before += share }
            return (before / whole)...((before + share) / whole)
        }
    }

    /// Shortens a slot so the piece's round ends leave a gap to the next.
    private static func inset(_ slot: ClosedRange<Double>) -> ClosedRange<Double> {
        let length = Double.pi * (LimitGauge.width - LimitGauge.trackWidth) / 2
        let end = (pieceWidth + gap) / 2 / length
        let middle = (slot.lowerBound + slot.upperBound) / 2
        return min(slot.lowerBound + end, middle)...max(slot.upperBound - end, middle)
    }
}
