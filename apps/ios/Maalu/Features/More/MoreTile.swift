import SwiftUI

/// One place to go from More: an icon beside its name, on a white pill.
struct MoreTile: View {
    let item: MoreItem
    /// How many things wait there; nothing shows at zero.
    var count = 0

    var body: some View {
        HStack(spacing: 12) {
            Image(systemName: item.systemImage)
                .font(.app(.body).weight(.medium))
                .foregroundStyle(Color.brand)
                .frame(width: 24)
            Text(item.title)
                .font(.app(.subheadline))
                .foregroundStyle(.primary)
                .lineLimit(2)
                .multilineTextAlignment(.leading)
            if count > 0 {
                Spacer(minLength: 0)
                Text(count, format: .number)
                    .font(.app(.footnote).weight(.semibold))
                    .foregroundStyle(.white)
                    .padding(.horizontal, 7)
                    .frame(minWidth: 22, minHeight: 22)
                    .background(.red, in: .capsule)
                    .accessibilityLabel("\(count) waiting")
            }
        }
        .padding(.horizontal, 16)
        .padding(.vertical, 8)
        .frame(maxWidth: .infinity, minHeight: 48, alignment: .leading)
        .card(radius: 24, elevation: 1)
    }
}
