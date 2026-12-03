import SwiftUI

/// Slanted bands across a frame, to fill faintly behind a heading. They run past its edges, so clip them.
struct DiagonalStripes: Shape {
    var width: CGFloat = 7

    func path(in rect: CGRect) -> Path {
        var path = Path()
        for start in stride(from: rect.minX - rect.height, to: rect.maxX, by: width * 2) {
            path.move(to: CGPoint(x: start, y: rect.maxY))
            path.addLine(to: CGPoint(x: start + rect.height, y: rect.minY))
            path.addLine(to: CGPoint(x: start + rect.height + width, y: rect.minY))
            path.addLine(to: CGPoint(x: start + width, y: rect.maxY))
            path.closeSubpath()
        }
        return path
    }
}
