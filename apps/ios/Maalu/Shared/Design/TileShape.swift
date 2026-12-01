import SwiftUI

extension Shape where Self == UnevenRoundedRectangle {
    /// A row of stacked tiles: big corners at the group's ends, small ones between.
    static func tile(isFirst: Bool, isLast: Bool) -> UnevenRoundedRectangle {
        let top = isFirst ? Radius.card : 6
        let bottom = isLast ? Radius.card : 6
        return UnevenRoundedRectangle(topLeadingRadius: top, bottomLeadingRadius: bottom, bottomTrailingRadius: bottom, topTrailingRadius: top, style: .continuous)
    }
}
