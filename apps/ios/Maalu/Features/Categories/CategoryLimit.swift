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
    /// It counts other categories too.
    var isShared = false

    /// What it is called and how far along it is, in words. A limit can cover several categories.
    func summary(currency: String) -> String {
        let used = MoneyFormat.string(Money.decimal(activity) ?? 0, currency: currency)
        return "\(name) limit: \(used) of \(MoneyFormat.string(total, currency: currency)), \(percent)%, \(String(localized: BudgetStatus.title(status)))"
    }

    /// The limit that lists the category itself in the period shown; a parent's limit is not repeated on its sub-categories.
    /// Monthly limits come before limits for set dates.
    static func covering(_ id: String, in budget: Budget) -> CategoryLimit? {
        let lists = { (categories: [BudgetCategoryRef]) in categories.contains { $0.id == id } }
        if let index = budget.lines.firstIndex(where: { lists($0.categories) }) {
            let line = budget.lines[index]
            return CategoryLimit(name: line.name, activity: line.activity, total: line.allowed, percent: line.percent, status: line.status, place: index, isShared: line.categories.count > 1)
        }
        guard let line = budget.fixedLinesInPeriod.first(where: { lists($0.categories) }) else { return nil }
        let place = budget.lines.count + (budget.fixedLines.firstIndex(of: line) ?? 0)
        return CategoryLimit(name: line.name, activity: line.activity, total: Money.decimal(line.amount) ?? 0, percent: line.percent, status: line.status, place: place, isShared: line.categories.count > 1)
    }
}
