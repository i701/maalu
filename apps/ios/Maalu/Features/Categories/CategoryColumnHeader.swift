import SwiftUI

/// Names a group and its figure columns, and says which currency they are in.
struct CategoryColumnHeader: View {
    let hasLimits: Bool
    let currency: String?
    @Environment(\.dynamicTypeSize) private var typeSize
    private let widths = CategoryColumnWidths()

    var body: some View {
        HStack(spacing: 8) {
            Group {
                if let currency {
                    Text("\(Text(title)) · \(currency)")
                } else {
                    Text(title)
                }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .accessibilityAddTraits(.isHeader)
            // at the largest sizes the figures sit under the names, so there are no columns to name
            if currency != nil, !typeSize.isAccessibilitySize {
                Text("Spent")
                    .frame(width: widths.spent, alignment: .trailing)
                if hasLimits {
                    Color.clear
                        .frame(width: widths.bar, height: 1)
                    Text("Limit")
                        .frame(width: widths.limit, alignment: .trailing)
                }
            }
        }
        .font(.app(.caption))
        .bold()
        .textCase(.uppercase)
        .foregroundStyle(.secondary)
    }

    private var title: LocalizedStringResource {
        hasLimits ? "With a limit" : "No limit"
    }
}
