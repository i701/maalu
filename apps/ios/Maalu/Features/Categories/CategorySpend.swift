import Foundation

/// What a category spent in a period with its sub-categories' (the tree is one level), refunds already taken off.
struct CategorySpend: Equatable {
    var total: Decimal = 0
    var includesChildren = false

    /// By category id. A parent also gets its sub-categories'; no spending, no entry.
    static func byCategory(_ totals: [CategoryTotal]) -> [String: CategorySpend] {
        totals.filter(\.isExpense).reduce(into: [:]) { spend, total in
            spend[total.categoryId, default: CategorySpend()].total += total.value
            if let parent = total.parentId {
                spend[parent, default: CategorySpend()].total += total.value
                spend[parent, default: CategorySpend()].includesChildren = true
            }
        }
    }
}
