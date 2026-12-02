import SwiftUI

/// A paper receipt: rounded at the top, and the bottom edge torn into small scallops.
struct ReceiptShape: Shape {
    var cornerRadius: CGFloat = Radius.card
    var toothWidth: CGFloat = 16
    var toothDepth: CGFloat = 5

    func path(in rect: CGRect) -> Path {
        var path = Path()
        let teeth = max(Int((rect.width / toothWidth).rounded()), 1)
        let width = rect.width / CGFloat(teeth)
        path.move(to: CGPoint(x: rect.minX, y: rect.minY + cornerRadius))
        path.addArc(center: CGPoint(x: rect.minX + cornerRadius, y: rect.minY + cornerRadius), radius: cornerRadius, startAngle: .degrees(180), endAngle: .degrees(270), clockwise: false)
        path.addArc(center: CGPoint(x: rect.maxX - cornerRadius, y: rect.minY + cornerRadius), radius: cornerRadius, startAngle: .degrees(270), endAngle: .degrees(0), clockwise: false)
        path.addLine(to: CGPoint(x: rect.maxX, y: rect.maxY))
        for tooth in 0..<teeth {
            let start = rect.maxX - CGFloat(tooth) * width
            path.addQuadCurve(to: CGPoint(x: start - width, y: rect.maxY), control: CGPoint(x: start - width / 2, y: rect.maxY - toothDepth * 2))
        }
        path.closeSubpath()
        return path
    }
}
