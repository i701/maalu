import Foundation

/// One card of the category list: the families with a limit somewhere in them, or those with none.
struct CategoryGroup: Identifiable, Equatable {
    let hasLimits: Bool
    let rows: [CategoryTreeRow]

    var id: Bool { hasLimits }

    /// The tree's rows in two groups, limited first; an empty one is left out. A parent and its sub-categories stay
    /// together, whichever of them (open or not) has the limit.
    static func split(_ rows: [CategoryTreeRow], categories: [Category], isLimited: (Category) -> Bool) -> [CategoryGroup] {
        let limited = Set(categories.filter(isLimited).flatMap { [$0.id, $0.parentId].compactMap(\.self) })
        var inLimited = false
        var groups: [Bool: [CategoryTreeRow]] = [:]
        for row in rows {
            if !row.isChild { inLimited = limited.contains(row.id) }
            groups[inLimited, default: []].append(row)
        }
        return [true, false].compactMap { hasLimits in
            groups[hasLimits].map { CategoryGroup(hasLimits: hasLimits, rows: $0) }
        }
    }
}
