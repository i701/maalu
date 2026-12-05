import SwiftUI

extension TransactionType {
    /// The colour of this type's quick filter and of its token in the search field.
    var tint: Color {
        switch self {
        case .income: .success
        case .expense: .red
        case .transfer: .brand
        }
    }

    /// Green in, red out, blue for a transfer; deeper in light mode, where the system colours wash out, and a pale blue at night, which stands off the timeline's blue discs.
    func moneyColor(_ scheme: ColorScheme) -> Color {
        let isLight = scheme == .light
        return switch self {
        case .income: isLight ? .success : .green
        case .expense: isLight ? Color(red: 0.75, green: 0.09, blue: 0.12) : .red
        case .transfer: isLight ? .brand : Color(red: 0x8F / 255, green: 0xC1 / 255, blue: 1)
        }
    }
}
