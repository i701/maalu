import SwiftUI

/// An account's picture: its bank's logo on a circle of the bank's colour, or its first letter for any other.
struct AccountAvatar: View {
    let account: Account
    @ScaledMetric private var scale = 1.0

    var body: some View {
        if let brand = BankBrand(bank: account.bank) {
            Image(brand.logo)
                .resizable()
                .scaledToFit()
                .frame(width: brand.avatarLogoSize * scale, height: brand.avatarLogoSize * scale)
                .clipShape(.rect(cornerRadius: 4, style: .continuous))
                .frame(width: 36 * scale, height: 36 * scale)
                .background(brand.tint, in: .circle)
                .accessibilityLabel(account.bank ?? "")
        } else {
            Text(account.name.prefix(1).uppercased())
                .font(.app(.subheadline).weight(.semibold))
                .foregroundStyle(.secondary)
                .frame(width: 36 * scale, height: 36 * scale)
                .background(Color(.tertiarySystemFill), in: .circle)
                .accessibilityHidden(true)
        }
    }
}
