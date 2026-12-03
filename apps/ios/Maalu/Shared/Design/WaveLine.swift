import SwiftUI

/// A shallow wave along the middle of its frame.
struct WaveLine: Shape {
    var waveLength: CGFloat = 24

    func path(in rect: CGRect) -> Path {
        var path = Path()
        let halves = max(Int((rect.width / (waveLength / 2)).rounded()), 1)
        let width = rect.width / CGFloat(halves)
        path.move(to: CGPoint(x: rect.minX, y: rect.midY))
        for half in 0..<halves {
            let start = rect.minX + CGFloat(half) * width
            // a quad curve reaches half way to its control point, so each hump just fills the frame
            let control = CGPoint(x: start + width / 2, y: half.isMultiple(of: 2) ? rect.midY - rect.height : rect.midY + rect.height)
            path.addQuadCurve(to: CGPoint(x: start + width, y: rect.midY), control: control)
        }
        return path
    }
}

extension WaveLine {
    /// The thin, quiet stroke a divider wants.
    func faint() -> some View {
        stroke(Color.inkTertiary.opacity(0.7), style: StrokeStyle(lineWidth: 1, lineCap: .round))
            .frame(height: 4)
            .accessibilityHidden(true)
    }
}
