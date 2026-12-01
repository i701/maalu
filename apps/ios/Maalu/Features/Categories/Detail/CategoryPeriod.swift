import Foundation

/// One budget period of a category: what it spent, and the per-period limit it counted against then.
struct CategoryPeriod: Identifiable {
    /// The period's month, `2026-12`.
    let id: String
    let span: Span
    let spent: Decimal
    let limit: CategoryLimit?

    /// What its bar stands for: the limit's spending where there is one, since a limit can count other categories too.
    var measured: Decimal { limit.flatMap { Money.decimal($0.activity) } ?? spent }

    /// Oldest first. `budgets` is by month; a parent's spending takes in its sub-categories'.
    static func history(of category: Category, months: [MonthlyPoint], spending: CategoryMonths, budgets: [String: Budget]) -> [CategoryPeriod] {
        let rows = spending.categories.filter { $0.type == "expense" && ($0.categoryId == category.id || (category.childCount > 0 && $0.parent == category.name)) }
        return months.compactMap { month in
            guard let span = month.span else { return nil }
            let index = spending.months.firstIndex(of: month.month)
            let spent = index.map { index in rows.reduce(Decimal.zero) { $0 + $1.value(at: index) } } ?? 0
            let limit = budgets[month.month].flatMap { budget in
                // limits for set dates run across periods, so they say nothing about one
                CategoryLimit.covering(category.id, in: budget).flatMap { $0.place < budget.lines.count ? $0 : nil }
            }
            return CategoryPeriod(id: month.month, span: span, spent: spent, limit: limit)
        }
    }

    /// The finished periods worth judging: from the first with any spending, so the empty ones before the records began don't count.
    static func finished(_ periods: [CategoryPeriod], now: Date = .now) -> [CategoryPeriod] {
        periods.drop { $0.measured == 0 }.filter { !$0.span.contains(now) }
    }

    /// How many finished periods with a limit stayed inside it.
    static func record(_ periods: [CategoryPeriod], now: Date = .now) -> (within: Int, of: Int) {
        let judged = finished(periods, now: now).compactMap(\.limit)
        return (judged.filter { $0.status != "over" }.count, judged.count)
    }
}
