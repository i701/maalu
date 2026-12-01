import SwiftUI

extension Color {
    /// The softer status colours of a category's history.
    init(historyStatus status: String) {
        switch status {
        case "over": self.init(red: 0xE2 / 255, green: 0x4B / 255, blue: 0x4A / 255)
        case "warning": self.init(red: 0xEF / 255, green: 0x9F / 255, blue: 0x27 / 255)
        default: self.init(red: 0x37 / 255, green: 0x8A / 255, blue: 0xDD / 255)
        }
    }
}
