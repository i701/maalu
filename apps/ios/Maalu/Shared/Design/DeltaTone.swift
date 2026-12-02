import SwiftUI

/// Whether a change is good news, bad news or neither; the colour follows, and is never the only signal (the chip has an arrow and words).
enum DeltaTone {
    case good, bad, caution, neutral

    /// Dark mode takes the system's brighter green and red, as `TransactionAmount` does; caution is a dark amber on light and orange on dark.
    func ink(in scheme: ColorScheme) -> Color {
        let isLight = scheme == .light
        switch self {
        case .good: return isLight ? .success : .green
        case .bad: return isLight ? Color(red: 0.75, green: 0.09, blue: 0.12) : .red
        case .caution: return isLight ? Color(red: 0.6, green: 0.35, blue: 0) : .orange
        case .neutral: return .secondary
        }
    }
}
