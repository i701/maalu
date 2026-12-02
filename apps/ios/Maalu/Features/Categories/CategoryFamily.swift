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

extension CategoryFamily {
    /// Where a row sits in the tiles of a family. A parent is a tile of its own and its open sub-categories are another under it, so opening a parent never changes the parent's tile and the new rows just appear below it. The shared limits close whichever tile comes last.
    struct TileSlot: Equatable {
        /// This tile is the group's first or last, which gets the big corners.
        let isFirst: Bool
        let isLast: Bool
        /// The row opens or closes its tile.
        let startsTile: Bool
        let endsTile: Bool
    }

    func slot(of rowID: String, isFirstFamily: Bool, isLastFamily: Bool) -> TileSlot {
        let hasChildren = rows.count > 1
        let hasShared = !sharedLimits.isEmpty
        if rowID == id {
            return TileSlot(isFirst: isFirstFamily, isLast: isLastFamily && !hasChildren, startsTile: true, endsTile: hasChildren || !hasShared)
        }
        return TileSlot(isFirst: false, isLast: isLastFamily, startsTile: rowID == rows[1].id, endsTile: rowID == rows.last?.id && !hasShared)
    }

    func sharedSlot(isLastFamily: Bool, isLastLimit: Bool) -> TileSlot {
        TileSlot(isFirst: false, isLast: isLastFamily, startsTile: false, endsTile: isLastLimit)
    }
}
