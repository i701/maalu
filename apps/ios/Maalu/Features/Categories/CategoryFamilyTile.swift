import SwiftUI

/// The part of a tile behind one of a family's rows: rounded only where the tile starts and ends.
struct CategoryFamilyTile: View {
    let slot: CategoryFamily.TileSlot

    var body: some View {
        let tile = UnevenRoundedRectangle.tile(isFirst: slot.isFirst, isLast: slot.isLast).cornerRadii
        let top = slot.startsTile ? tile.topLeading : 0
        let bottom = slot.endsTile ? tile.bottomLeading : 0
        let shape = UnevenRoundedRectangle(topLeadingRadius: top, bottomLeadingRadius: bottom, bottomTrailingRadius: bottom, topTrailingRadius: top, style: .continuous)
        SurfaceFill(shape: shape, runsUp: !slot.startsTile, runsDown: !slot.endsTile)
            .padding(.horizontal, Spacing.screen)
            // half the gap between two tiles on each side of it
            .padding(.top, slot.startsTile ? 2 : 0)
            .padding(.bottom, slot.endsTile ? 2 : 0)
    }
}
