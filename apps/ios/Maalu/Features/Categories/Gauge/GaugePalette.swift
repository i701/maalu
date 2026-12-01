import SwiftUI

/// The gauge's colours by rank, so neighbours always differ; "Other" is the last.
enum GaugePalette {
    private static let colors: [Color] = [
        Color(red: 0x37 / 255, green: 0x8A / 255, blue: 0xDD / 255),
        Color(red: 0xD4 / 255, green: 0x53 / 255, blue: 0x7E / 255),
        Color(red: 0xEF / 255, green: 0x9F / 255, blue: 0x27 / 255),
        Color(red: 0x63 / 255, green: 0x99 / 255, blue: 0x22 / 255),
        Color(red: 0x1D / 255, green: 0x9E / 255, blue: 0x75 / 255),
    ]

    static func color(_ rank: Int) -> Color {
        colors[rank % colors.count]
    }
}
