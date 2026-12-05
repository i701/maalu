import SwiftUI

/// The header's colour: slowly drifting pools of periwinkle sky (light) or royal navy (dark), each its own size and angle (`GlowPool`), with film grain over them. It holds
/// still with Reduce Motion.
struct HeaderBackdrop: View {
    @Environment(\.colorScheme) private var scheme
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        TimelineView(.animation(minimumInterval: 1.0 / 30, paused: reduceMotion)) { timeline in
            Canvas { context, size in
                draw(scheme == .dark ? GlowPool.dark : GlowPool.light, in: context, size: size, at: timeline.date.timeIntervalSinceReferenceDate)
            }
        }
        .colorEffect(ShaderLibrary.grain(.float(scheme == .dark ? 0.05 : 0.04)))
    }

    private func draw(_ pools: [GlowPool], in context: GraphicsContext, size: CGSize, at time: TimeInterval) {
        for (index, pool) in pools.enumerated() {
            var layer = context
            // each pool wanders and leans a little on its own period, so the pattern never repeats as a whole
            let phase = Double(index) * 1.7
            let period = 6 + Double(index) * 1.5
            layer.translateBy(
                x: size.width * (pool.center.x + 0.06 * sin(time / period + phase)),
                y: size.height * (pool.center.y + 0.05 * cos(time / (period + 2) + phase))
            )
            layer.rotate(by: pool.tilt + .degrees(6 * sin(time / (period + 4) + phase)))
            // a circle stretched into the pool's ellipse, so the fade follows its shape
            layer.scaleBy(x: size.width * pool.width / 2, y: size.height * pool.height / 2)
            let fade = Gradient(stops: [
                .init(color: pool.color, location: 0),
                .init(color: pool.color.opacity(0.75), location: 0.35),
                .init(color: pool.color.opacity(0.25), location: 0.7),
                .init(color: pool.color.opacity(0), location: 1),
            ])
            layer.fill(Path(ellipseIn: CGRect(x: -1, y: -1, width: 2, height: 2)), with: .radialGradient(fade, center: .zero, startRadius: 0, endRadius: 1))
        }
    }
}
