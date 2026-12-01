import SwiftUI

/// A group's heading and its families, each a tile.
struct CategoryGroupSection: View {
    let group: CategoryGroup
    let model: CategoriesModel
    let onOpen: (Category) -> Void
    let onEdit: (Category) -> Void
    let onMerge: (Category) -> Void
    let onDelete: (Category) -> Void

    private static let padding = 12.0
    private static let insets = EdgeInsets(top: 2, leading: Spacing.screen + padding, bottom: 2, trailing: Spacing.screen + padding)

    var body: some View {
        CategoryColumnHeader(hasLimits: group.hasLimits, currency: model.currency)
            .listRowInsets(EdgeInsets(top: 16, leading: Self.insets.leading, bottom: 6, trailing: Self.insets.trailing))
            .listRowBackground(Color.clear)
            .listRowSeparator(.hidden)
        let families = CategoryFamily.split(group.rows) { model.limit(for: $0) }
        ForEach(families) { family in
            let isFirst = family.id == families.first?.id
            let isLast = family.id == families.last?.id
            ForEach(family.rows) { row in
                let category = row.category
                CategoryListRow(row: row, showsLimitColumns: group.hasLimits, model: model, onOpen: { onOpen(category) }, onEdit: { onEdit(category) })
                    .listRowInsets(Self.insets)
                    .listRowBackground(CategoryFamilyTile(isFirstFamily: isFirst, isLastFamily: isLast, startsTile: row.id == family.id, endsTile: row.id == family.rows.last?.id && family.sharedLimits.isEmpty))
                    .listRowSeparator(.hidden)
                    .swipeActions(edge: .trailing) {
                        if !category.isSalary {
                            Button("Delete", systemImage: "trash", role: .destructive) { onDelete(category) }
                            Button("Merge", systemImage: "arrow.triangle.merge") { onMerge(category) }
                        }
                    }
            }
            if let currency = model.currency {
                ForEach(family.sharedLimits, id: \.place) { limit in
                    CategorySharedLimitRow(limit: limit, currency: currency)
                        .listRowInsets(Self.insets)
                        .listRowBackground(CategoryFamilyTile(isFirstFamily: isFirst, isLastFamily: isLast, startsTile: false, endsTile: limit.place == family.sharedLimits.last?.place))
                        .listRowSeparator(.hidden)
                }
            }
        }
    }
}
