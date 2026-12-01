import Foundation

/// A line of the category tree.
struct CategoryTreeRow: Identifiable, Equatable {
    let category: Category
    var isChild = false
    var hasChildren = false
    var isOpen = false

    var id: String { category.id }

    /// Parents with their sub-categories under them when open. A search opens every parent that has a match and keeps it as the heading.
    static func rows(_ categories: [Category], open: Set<String>, search: String = "") -> [CategoryTreeRow] {
        let typed = search.trimmingCharacters(in: .whitespaces)
        let matches = { (category: Category) in typed.isEmpty || category.path.localizedStandardContains(typed) }
        let ids = Set(categories.map(\.id))
        let children = Dictionary(grouping: categories) { category in category.parentId.flatMap { ids.contains($0) ? $0 : nil } ?? "" }
        return (children[""] ?? []).flatMap { parent -> [CategoryTreeRow] in
            let all = children[parent.id] ?? []
            let found = all.filter(matches)
            guard matches(parent) || !found.isEmpty else { return [] }
            let isOpen = typed.isEmpty ? open.contains(parent.id) : !found.isEmpty
            let top = CategoryTreeRow(category: parent, hasChildren: !all.isEmpty, isOpen: isOpen)
            return [top] + (isOpen ? found.map { CategoryTreeRow(category: $0, isChild: true) } : [])
        }
    }
}
