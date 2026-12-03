import SwiftUI

/// What one slab shows when it is shut: its role, an amount, and the account chip in the corner that opens the list.
struct TransferSlabFace<Amount: View>: View {
    let role: LocalizedStringResource
    let account: Account?
    /// Nothing typed yet, so the zero stays light.
    let isEmpty: Bool
    let onChoose: () -> Void
    /// Extra room at the top, for the arrow that overlaps the top of the lower slab.
    var topInset: CGFloat = 0
    @ViewBuilder let amount: Amount

    var body: some View {
        ZStack {
            VStack(alignment: .leading, spacing: 2) {
                HStack {
                    Text(role)
                    Spacer()
                    if let account {
                        Text(account.numberAndBalance)
                            .lineLimit(1)
                    }
                }
                .font(.app(.footnote))
                .foregroundStyle(.secondary)
                Spacer(minLength: 0)
                amount
                    .font(.app(.title).weight(isEmpty ? .quiet : .figure))
                    .padding(.trailing, 130)
            }
            .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
            Button(action: onChoose) {
                HStack(spacing: 8) {
                    Text(account?.name ?? String(localized: "Choose"))
                        .font(.app(.footnote).weight(.name))
                        .lineLimit(1)
                    Image(systemName: "chevron.up.chevron.down")
                        .font(.app(.caption2))
                        .foregroundStyle(.secondary)
                }
                .padding(.horizontal, 12)
                .frame(height: 30)
                .background(Color.primary.opacity(0.06), in: .capsule)
            }
            .buttonStyle(.pressable)
            .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .bottomTrailing)
            .accessibilityLabel("\(String(localized: role)): \(account?.name ?? String(localized: "no account")). Choose another account")
        }
        .padding(16)
        .padding(.top, topInset)
        .frame(maxWidth: .infinity)
        .frame(height: TransferSlabLayout.slabHeight)
    }
}
