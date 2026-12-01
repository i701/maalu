import SwiftUI

/// A bank the app has a logo for, in the bank's own colour.
enum BankBrand {
    case mib, bml

    init?(bank: String?) {
        switch bank?.trimmingCharacters(in: .whitespaces).lowercased() {
        case "mib": self = .mib
        case "bml": self = .bml
        default: return nil
        }
    }

    var logo: String {
        switch self {
        case .mib: "BankMIB"
        case .bml: "BankBML"
        }
    }

    var tint: Color {
        switch self {
        case .mib: Color(red: 0, green: 0.416, blue: 0.302)
        case .bml: Color(red: 0.886, green: 0.106, blue: 0.137)
        }
    }

    /// MIB's logo is a white tile, which looks larger than BML's mark on its own red.
    var avatarLogoSize: CGFloat {
        switch self {
        case .mib: 20
        case .bml: 24
        }
    }
}
