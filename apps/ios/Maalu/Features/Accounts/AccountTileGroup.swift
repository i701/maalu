import SwiftUI

/// A heading over its accounts as stacked tiles.
struct AccountTileGroup: View {
    let section: AccountGroupSection
    let model: AccountsModel

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(verbatim: section.title)
                .font(.app(.subheadline))
                .foregroundStyle(Color.inkSecondary)
                .padding(.horizontal, 4)
                .accessibilityAddTraits(.isHeader)
            VStack(spacing: 2) {
                ForEach(section.accounts) { account in
                    let shape: UnevenRoundedRectangle = .tile(isFirst: account.id == section.accounts.first?.id, isLast: account.id == section.accounts.last?.id)
                    NavigationLink(value: AccountRoute(id: account.id)) {
                        AccountRow(account: account, baseCurrency: model.summary?.currency, trend: model.trends[account.id], statement: model.statements[account.id])
                            .padding(.horizontal, 14)
                            .padding(.vertical, 12)
                            .foregroundStyle(Color.ink, Color.inkSecondary, Color.inkTertiary)
                            .background { SurfaceFill(shape: shape) }
                            .contentShape(shape)
                    }
                    .buttonStyle(.pressable)
                }
            }
        }
    }
}
