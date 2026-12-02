import SwiftUI

/// Something to look at but not an error: an amber card with an icon, a message and, if there is one, a one-word action.
struct WarningBanner: View {
    let message: String
    var action: (title: LocalizedStringKey, perform: () -> Void)?
    @Environment(\.colorScheme) private var scheme

    private var amber: Color { Color(red: 0xEF / 255, green: 0x9F / 255, blue: 0x27 / 255) }

    var body: some View {
        HStack(alignment: .firstTextBaseline, spacing: 10) {
            Image(systemName: "exclamationmark.triangle")
                .foregroundStyle(amber)
            Text(message)
                .font(.app(.subheadline))
                .foregroundStyle(scheme == .dark ? amber.mix(with: .white, by: 0.5) : Color(red: 0.45, green: 0.27, blue: 0))
                .frame(maxWidth: .infinity, alignment: .leading)
            if let action {
                Button(action.title, action: action.perform)
                    .font(.app(.subheadline).weight(.semibold))
                    .foregroundStyle(scheme == .dark ? amber : Color(red: 0.6, green: 0.35, blue: 0))
            }
        }
        .padding(14)
        .background(amber.opacity(scheme == .dark ? 0.16 : 0.15), in: .rect(cornerRadius: Radius.tile, style: .continuous))
        // a solid base under the amber, or it turns khaki over the blue header
        .background(Color(.secondarySystemGroupedBackground), in: .rect(cornerRadius: Radius.tile, style: .continuous))
        .accessibilityElement(children: .contain)
    }
}
