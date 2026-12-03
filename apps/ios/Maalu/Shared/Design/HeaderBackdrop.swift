import SwiftUI

/// The header's colour: a slow mesh gradient in the logo's sky blue (light) or midnight blue (dark) with film grain over it. It holds still with Reduce Motion.
struct HeaderBackdrop: View {
    @Environment(\.colorScheme) private var scheme
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        TimelineView(.animation(minimumInterval: 1.0 / 30, paused: reduceMotion)) { timeline in
            MeshGradient(width: 3, height: 3, points: points(at: timeline.date.timeIntervalSinceReferenceDate), colors: colors)
        }
        .colorEffect(ShaderLibrary.grain(.float(scheme == .dark ? 0.05 : 0.04)))
    }

    /// The corners stay put; the edge middles slide along their edge and the centre wanders, each on its own period.
    private func points(at time: TimeInterval) -> [SIMD2<Float>] {
        func drift(_ period: Double, _ phase: Double) -> Float { Float(sin(time / period + phase)) * 0.08 }
        return [
            [0, 0], [0.5 + drift(7, 0), 0], [1, 0],
            [0, 0.5 + drift(9, 1)], [0.5 + drift(8, 2), 0.5 + drift(6, 3)], [1, 0.5 + drift(10, 4)],
            [0, 1], [0.5 + drift(11, 5), 1], [1, 1],
        ]
    }

    private var colors: [Color] {
        scheme == .dark
            ? [
                Color(hex: 0x061B3F), Color(hex: 0x0A2A5E), Color(hex: 0x07204A),
                Color(hex: 0x051938), Color(hex: 0x08234F), Color(hex: 0x061D42),
                Color(hex: 0x020D22), Color(hex: 0x031026), Color(hex: 0x020D22),
            ]
            : [
                Color(hex: 0x72C3F2), Color(hex: 0x9DD8F7), Color(hex: 0x86B9F5),
                Color(hex: 0xA9DDF8), Color(hex: 0x8FCDF6), Color(hex: 0xB9E3FA),
                Color(hex: 0xDDF1FB), Color(hex: 0xE6F4FC), Color(hex: 0xDEEBFB),
            ]
    }
}

private extension Color {
    init(hex: UInt32) {
        self.init(red: Double(hex >> 16 & 0xFF) / 255, green: Double(hex >> 8 & 0xFF) / 255, blue: Double(hex & 0xFF) / 255)
    }
}
