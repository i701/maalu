import SwiftUI

/// Something to look at but not an error: an amber card headed by an icon and "Warning" (with a one-word action, if there is one), the message under a rule.
struct WarningBanner: View {
    let message: String
    var action: (title: LocalizedStringKey, perform: () -> Void)?
    @Environment(\.colorScheme) private var scheme

    private var amber: Color { Color(red: 0xEF / 255, green: 0x9F / 255, blue: 0x27 / 255) }

    var body: some View {
        VStack(spacing: 0) {
            HStack(spacing: 8) {
                Image(systemName: "exclamationmark.triangle")
                    .foregroundStyle(amber)
                    .accessibilityHidden(true)
                Text("Warning")
                    .textCase(.uppercase)
                    .tracking(0.8)
                    .fontWeight(.semibold)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .accessibilityAddTraits(.isHeader)
                if let action {
                    Button(action: action.perform) {
                        Text(action.title)
                            .fontWeight(.semibold)
                            // a taller target than the slim header
                            .padding(.vertical, 12)
                            .contentShape(.rect)
                            .padding(.vertical, -12)
                    }
                    .foregroundStyle(scheme == .dark ? amber : Color(red: 0.6, green: 0.35, blue: 0))
                }
            }
            .padding(.horizontal, 14)
            .padding(.vertical, 6)
            .background(DiagonalStripes().fill(amber.opacity(0.06)))
            Rectangle()
                .fill(amber.opacity(0.12))
                .frame(height: 1)
            Text(message)
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(14)
        }
        .font(.app(.footnote))
        .foregroundStyle(scheme == .dark ? amber.mix(with: .white, by: 0.5) : Color(red: 0.45, green: 0.27, blue: 0))
        // the stripes run past the header, out through the card's corners
        .clipShape(.rect(cornerRadius: Radius.tile, style: .continuous))
        .background(amber.opacity(scheme == .dark ? 0.16 : 0.15), in: .rect(cornerRadius: Radius.tile, style: .continuous))
        // a solid base under the amber, or it turns khaki over the blue header
        .background(Color.surface, in: .rect(cornerRadius: Radius.tile, style: .continuous))
        .accessibilityElement(children: .contain)
    }
}
