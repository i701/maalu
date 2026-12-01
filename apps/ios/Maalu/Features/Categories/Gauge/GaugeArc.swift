import SwiftUI

/// Part of the upper half circle, from the left (0) to the right (1). `margin` is half the track's width, so the track fits the frame.
struct GaugeArc: Shape {
    var span: ClosedRange<Double> = 0...1
    let margin: CGFloat

    func path(in rect: CGRect) -> Path {
        Path { path in
            path.addArc(
                center: CGPoint(x: rect.midX, y: rect.maxY - margin),
                radius: rect.width / 2 - margin,
                startAngle: .degrees(180 + 180 * span.lowerBound),
                endAngle: .degrees(180 + 180 * span.upperBound),
                clockwise: false
            )
        }
    }
}
