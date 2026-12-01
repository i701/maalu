import SwiftUI

extension Color {
    /// The API's accent names (categories and tags) in deeper shades than the system's, mid-toned so they sit calmly on both light and dark.
    init(accent name: String?) {
        switch name {
        case "blue": self.init(rgb: 0x2F7BC8)
        case "green": self.init(rgb: 0x2E8B4E)
        case "orange": self.init(rgb: 0xCC6B2C)
        case "violet": self.init(rgb: 0x7C5CB8)
        case "pink": self.init(rgb: 0xC2466C)
        case "amber": self.init(rgb: 0xB88A1E)
        case "lime": self.init(rgb: 0x1F8F83)
        default: self.init(rgb: 0x727A84)
        }
    }

    private init(rgb: UInt32) {
        self.init(red: Double(rgb >> 16 & 0xFF) / 255, green: Double(rgb >> 8 & 0xFF) / 255, blue: Double(rgb & 0xFF) / 255)
    }
}
