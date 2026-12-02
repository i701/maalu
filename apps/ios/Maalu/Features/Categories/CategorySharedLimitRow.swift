import SwiftUI

/// A limit several categories count against, under them: its name, what they spent together, and its bar.
struct CategorySharedLimitRow: View {
    let limit: CategoryLimit
    let currency: String
    @ScaledMetric private var height = 34.0
    @ScaledMetric private var childIndent = 20.0
    @Environment(\.dynamicTypeSize) private var typeSize
    private let widths = CategoryColumnWidths()

    var body: some View {
        let layout = typeSize.isAccessibilitySize ? AnyLayout(VStackLayout(alignment: .leading)) : AnyLayout(HStackLayout(spacing: 8))
        layout {
            // the link says it is shared; it sits where a sub-category's dot would
            HStack(spacing: 8) {
                Image(systemName: "link")
                    .imageScale(.small)
                    .frame(width: 8)
                Text(limit.name)
                    .lineLimit(typeSize.isAccessibilitySize ? nil : 1)
            }
            .padding(.leading, childIndent)
            .foregroundStyle(.secondary)
            .frame(maxWidth: .infinity, alignment: .leading)
            HStack(spacing: 8) {
                CategorySpentCell(spent: Money.decimal(limit.activity) ?? 0, limit: limit, isLimited: true, currency: currency)
                    .frame(width: widths.spent, alignment: .trailing)
                CategoryLimitBar(limit: limit)
                    .frame(width: widths.bar)
                Text(MoneyFormat.column(limit.total))
                    .numericFont()
                    .foregroundStyle(.secondary)
                    .lineLimit(1)
                    .minimumScaleFactor(0.7)
                    .frame(width: widths.limit, alignment: .trailing)
            }
        }
        .font(.app(.footnote))
        .frame(minHeight: height)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("Shared. \(limit.summary(currency: currency))")
    }
}
