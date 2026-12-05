import SwiftUI

/// One soft ellipse of light in the header backdrop. Places and sizes are shares of the header, so a pool keeps its shape on any screen.
struct GlowPool {
    let hex: UInt32
    let center: UnitPoint
    let width: CGFloat
    let height: CGFloat
    let tilt: Angle

    var color: Color {
        Color(red: Double(hex >> 16 & 0xFF) / 255, green: Double(hex >> 8 & 0xFF) / 255, blue: Double(hex & 0xFF) / 255)
    }

    /// Colours read from the Gemini app, a faint wash under pools of unlike size and angle; placed by eye, with the deepest on the left.
    static let light = [
        GlowPool(hex: 0xDCEBFD, center: UnitPoint(x: 0.5, y: 0), width: 2.2, height: 1.7, tilt: .zero),
        GlowPool(hex: 0xC2F0FF, center: UnitPoint(x: 0.12, y: 0.04), width: 0.71, height: 1.17, tilt: .degrees(-8.69)),
        GlowPool(hex: 0xBBDDFC, center: UnitPoint(x: 0.35, y: 0.23), width: 1.54, height: 1.42, tilt: .degrees(25.2)),
        GlowPool(hex: 0xA6CEFF, center: UnitPoint(x: -0.01, y: 0.19), width: 1.55, height: 1.77, tilt: .degrees(34.33)),
    ]

    static let dark = [
        GlowPool(hex: 0x0C1943, center: UnitPoint(x: 0.5, y: 0), width: 2.2, height: 1.7, tilt: .zero),
        GlowPool(hex: 0x122A66, center: UnitPoint(x: 0.06, y: 0.32), width: 1.2, height: 0.98, tilt: .degrees(25.14)),
        GlowPool(hex: 0x17296B, center: UnitPoint(x: 0.18, y: 0.42), width: 1.29, height: 0.63, tilt: .degrees(22.75)),
        GlowPool(hex: 0x1F3892, center: UnitPoint(x: 0.01, y: 0.59), width: 3, height: 3, tilt: .degrees(7.87)),
    ]
}
