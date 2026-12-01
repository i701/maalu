import SwiftUI

/// The part of a family's tile behind one of its rows: rounded only where the tile starts and ends.
struct CategoryFamilyTile: View {
    let isFirstFamily: Bool
    let isLastFamily: Bool
    let startsTile: Bool
    let endsTile: Bool

    var body: some View {
        let tile = UnevenRoundedRectangle.tile(isFirst: isFirstFamily, isLast: isLastFamily).cornerRadii
        let top = startsTile ? tile.topLeading : 0
        let bottom = endsTile ? tile.bottomLeading : 0
        UnevenRoundedRectangle(topLeadingRadius: top, bottomLeadingRadius: bottom, bottomTrailingRadius: bottom, topTrailingRadius: top, style: .continuous)
            .fill(Color(.secondarySystemGroupedBackground))
            .padding(.horizontal, Spacing.screen)
            // half the gap between two tiles on each side of it
            .padding(.top, startsTile ? 2 : 0)
            .padding(.bottom, endsTile ? 2 : 0)
    }
}
