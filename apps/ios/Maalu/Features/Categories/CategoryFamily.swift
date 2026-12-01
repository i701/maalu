import Foundation

/// One tile of the category list: a parent with its open sub-categories, then a line for each limit they share.
struct CategoryFamily: Identifiable, Equatable {
    let rows: [CategoryTreeRow]
    let sharedLimits: [CategoryLimit]

    var id: String { rows.first?.id ?? "" }

    /// A group's rows cut at each top-level category. A shared limit is drawn once per tile, never on the rows it counts.
    static func split(_ rows: [CategoryTreeRow], limit: (Category) -> CategoryLimit?) -> [CategoryFamily] {
        rows.reduce(into: [[CategoryTreeRow]]()) { families, row in
            if row.isChild, !families.isEmpty {
                families[families.count - 1].append(row)
            } else {
                families.append([row])
            }
        }
        .map { family in
            var places: Set<Int> = []
            let shared = family.compactMap { limit($0.category) }.filter { $0.isShared && places.insert($0.place).inserted }
            return CategoryFamily(rows: family, sharedLimits: shared)
        }
    }
}
