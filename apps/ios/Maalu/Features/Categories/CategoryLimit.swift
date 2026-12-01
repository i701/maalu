import Foundation

/// A limit as the Categories screen shows it, whether it runs by period or for set dates.
struct CategoryLimit: Equatable {
    let name: String
    let activity: String
    let total: Decimal
    let percent: Int
    let status: String
    /// The limit's place among all the budget's limits, so it keeps its colour whichever period is picked.
    let place: Int

    /// The limit a category counts against in the period shown: one that lists it, else one that lists its parent.
    /// Monthly limits come before limits for set dates.
    static func covering(_ categoryID: String, parent parentID: String?, in budget: Budget) -> CategoryLimit? {
        direct(categoryID, in: budget) ?? parentID.flatMap { direct($0, in: budget) }
    }

    private static func direct(_ id: String, in budget: Budget) -> CategoryLimit? {
        let lists = { (categories: [BudgetCategoryRef]) in categories.contains { $0.id == id } }
        if let index = budget.lines.firstIndex(where: { lists($0.categories) }) {
            let line = budget.lines[index]
            return CategoryLimit(name: line.name, activity: line.activity, total: line.allowed, percent: line.percent, status: line.status, place: index)
        }
        guard let line = budget.fixedLinesInPeriod.first(where: { lists($0.categories) }) else { return nil }
        let place = budget.lines.count + (budget.fixedLines.firstIndex(of: line) ?? 0)
        return CategoryLimit(name: line.name, activity: line.activity, total: Money.decimal(line.amount) ?? 0, percent: line.percent, status: line.status, place: place)
    }
}
