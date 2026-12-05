import SwiftUI

/// The fill behind a row or tile on the page. Dark mode's surface is close to the page, so there it also takes a faint blue edge, as cards do.
struct SurfaceFill: View {
    @Environment(\.colorScheme) private var scheme
    let shape: UnevenRoundedRectangle
    /// An end where the group carries on into the next row: no edge is drawn there.
    var runsUp = false
    var runsDown = false

    var body: some View {
        shape.fill(Color.surface)
            .overlay {
                if scheme == .dark { shape.strokeBorder(Elevation.edge.opacity(0.14), lineWidth: 1) }
            }
            // an open end is drawn past the row and cut off, edge and all
            .padding(.top, runsUp ? -2 : 0)
            .padding(.bottom, runsDown ? -2 : 0)
            .clipped()
    }
}

extension SurfaceFill {
    /// A row of a grouped list or form section, rounded only at the section's ends.
    static func row(isFirst: Bool, isLast: Bool) -> SurfaceFill {
        let top = isFirst ? Radius.card : 0
        let bottom = isLast ? Radius.card : 0
        let shape = UnevenRoundedRectangle(topLeadingRadius: top, bottomLeadingRadius: bottom, bottomTrailingRadius: bottom, topTrailingRadius: top, style: .continuous)
        return SurfaceFill(shape: shape, runsUp: !isFirst, runsDown: !isLast)
    }
}
