import SwiftUI

/// A line of the category tree: name, spent, limit bar and limit. Tapping opens the category; holding the row names its limit.
struct CategoryListRow: View {
    let row: CategoryTreeRow
    /// Off in the group without limits, where the figure takes the trailing edge.
    let showsLimitColumns: Bool
    let model: CategoriesModel
    let onOpen: () -> Void
    let onEdit: () -> Void
    @ScaledMetric private var childIndent = 20.0
    @ScaledMetric private var height = 34.0
    @Environment(\.dynamicTypeSize) private var typeSize
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    private let widths = CategoryColumnWidths()

    private var category: Category { row.category }

    var body: some View {
        let limit = model.limit(for: category)
        // a shared limit has a line of its own under the family
        let ownLimit = limit.flatMap { $0.isShared ? nil : $0 }
        // at the largest text sizes the columns go under the name
        let layout = typeSize.isAccessibilitySize ? AnyLayout(VStackLayout(alignment: .leading)) : AnyLayout(HStackLayout(spacing: 8))
        layout {
            HStack(spacing: 4) {
                Button(action: onOpen) {
                    HStack(spacing: 8) {
                        Circle()
                            .fill(Color(accent: category.color))
                            .frame(width: 8, height: 8)
                        Text(category.name)
                            .foregroundStyle(row.isChild ? Color.secondary : Color.primary)
                            // one line beside the columns; at the largest sizes the name has the row to itself and may wrap
                            .lineLimit(typeSize.isAccessibilitySize ? nil : 1)
                    }
                    .padding(.leading, row.isChild ? childIndent : 0)
                    .frame(minHeight: height)
                    .contentShape(.rect)
                }
                .buttonStyle(.pressableRow)
                if row.hasChildren {
                    Button(action: toggle) {
                        Label(row.isOpen ? "Hide \(category.name) sub-categories" : "Show \(category.name) sub-categories", systemImage: "chevron.right")
                            .labelStyle(.iconOnly)
                            .font(.app(.footnote))
                            .rotationEffect(.degrees(row.isOpen ? 90 : 0))
                            .frame(minWidth: 28, minHeight: height, alignment: .leading)
                            .contentShape(.rect)
                    }
                    .buttonStyle(.borderless)
                    .disabled(model.isSearching)
                }
                // the rest of the name column opens it too; VoiceOver already has the name's button
                Button(action: onOpen) {
                    Color.clear
                        .frame(maxWidth: .infinity, minHeight: height)
                        .contentShape(.rect)
                }
                .buttonStyle(.plain)
                .accessibilityHidden(true)
                // takes only what the name leaves, or it wraps
                .layoutPriority(-1)
            }
            if let currency = model.currency {
                HStack(spacing: 8) {
                    CategorySpentCell(spent: model.spend[category.id]?.total ?? 0, limit: ownLimit, isLimited: limit != nil, currency: currency)
                        .frame(width: widths.spent, alignment: .trailing)
                    if showsLimitColumns {
                        Group {
                            if let ownLimit {
                                CategoryLimitBar(limit: ownLimit)
                                    .accessibilityElement(children: .ignore)
                                    .accessibilityLabel(ownLimit.summary(currency: currency))
                            } else {
                                Color.clear
                            }
                        }
                        .frame(width: widths.bar)
                        .frame(maxHeight: height)
                        Text(ownLimit.map { MoneyFormat.column($0.total) } ?? "")
                            .numericFont()
                            .foregroundStyle(.secondary)
                            .lineLimit(1)
                            .minimumScaleFactor(0.7)
                            .frame(width: widths.limit, alignment: .trailing)
                            // the bar's label already says the limit
                            .accessibilityHidden(true)
                    }
                }
                .contentShape(.rect)
                .onTapGesture(perform: onOpen)
            }
        }
        .font(.app(.subheadline))
        .contextMenu {
            Section(category.summary) {
                if let limit, let currency = model.currency {
                    Text(limit.summary(currency: currency))
                }
                Button("Edit", systemImage: "pencil", action: onEdit)
            }
        }
    }

    private func toggle() {
        withAnimation(reduceMotion ? nil : .snappy) { model.toggle(category) }
    }
}
