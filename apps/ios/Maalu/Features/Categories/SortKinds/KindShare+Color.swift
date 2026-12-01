import SwiftUI

extension KindShare.Kind {
    var color: Color {
        switch self {
        case .need: Color(accent: "blue")
        case .want: Color(accent: "orange")
        case .unsorted: Color(accent: "slate")
        }
    }
}
