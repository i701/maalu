import SwiftUI

/// One place to go from More: an icon beside its name, on a white pill.
struct MoreTile: View {
    let item: MoreItem

    var body: some View {
        HStack(spacing: 12) {
            Image(systemName: item.systemImage)
                .font(.app(.body).weight(.medium))
                .foregroundStyle(Color.brand)
                .frame(width: 24)
            Text(item.title)
                .font(.app(.subheadline).weight(.medium))
                .foregroundStyle(.primary)
                .lineLimit(2)
                .multilineTextAlignment(.leading)
        }
        .padding(.horizontal, 16)
        .padding(.vertical, 8)
        .frame(maxWidth: .infinity, minHeight: 48, alignment: .leading)
        .card(radius: 24, elevation: 1)
    }
}
