import SwiftUI

/// The name of a bank the app has no logo for, in a grey chip beside the account's name.
struct AccountBankChip: View {
    let bank: String

    var body: some View {
        Text(bank)
            .font(.app(.caption).weight(.semibold))
            .lineLimit(1)
            .foregroundStyle(.secondary)
            .padding(.horizontal, 8)
            .padding(.vertical, 4)
            .background(Color.secondary.opacity(0.15), in: .rect(cornerRadius: 8, style: .continuous))
    }
}
