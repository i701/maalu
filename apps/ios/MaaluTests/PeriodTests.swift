import Foundation
import Testing
@testable import Maalu

@MainActor
struct PeriodTests {
    private func span(_ from: String, _ to: String) throws -> Span {
        try #require(Span(from: from, to: to))
    }

    private func days(_ span: Span) -> [String] {
        [ISODate.string(span.start), ISODate.string(span.end)]
    }

    @Test func aCalendarMonthIsToldApartFromABudgetPeriod() throws {
        #expect(try span("2026-10-01", "2026-10-31").isCalendarMonth)
        #expect(try !span("2026-12-25", "2027-01-24").isCalendarMonth)
        #expect(try !span("2026-10-01", "2026-10-30").isCalendarMonth)
        #expect(days(Span.month(containing: try #require(ISODate.date("2026-02-12")))) == ["2026-02-01", "2026-02-28"])
    }

    @Test func aRangeIsHeldAgainstTheSameNumberOfDaysBefore() throws {
        let range = try span("2026-03-01", "2026-03-10")
        #expect(range.days == 10)
        #expect(days(range.before) == ["2026-02-19", "2026-02-28"])
    }

    @Test func aBackwardsOrTooLongRangeIsRefused() throws {
        #expect(try span("2026-02-01", "2026-02-01").isUsableRange)
        #expect(try !span("2026-02-02", "2026-02-01").isUsableRange)
        #expect(try !span("2025-01-01", "2026-02-05").isUsableRange)
    }

    @Test func theComparisonIsNamedForWhatIsShown() throws {
        #expect(try span("2026-10-01", "2026-10-31").comparison(isCustom: false) == "last month")
        #expect(try span("2026-12-25", "2027-01-24").comparison(isCustom: false) == "last period")
        #expect(try span("2026-03-01", "2026-03-10").comparison(isCustom: true) == "the 10 days before")
        #expect(try span("2026-03-01", "2026-03-01").comparison(isCustom: true) == "the day before")
    }

    @Test func bothEndsAreInside() throws {
        let period = try span("2026-12-25", "2027-01-24")
        #expect(period.contains(period.start))
        #expect(period.contains(period.end))
        #expect(!period.contains(period.dayBefore))
        #expect(!period.contains(period.dayAfter))
    }

    @Test func aMonthWithoutDaysIsACalendarMonth() throws {
        // an older server sends no days
        let plain = MonthlyPoint(month: "2026-02", income: "0", expense: "0")
        #expect(days(try #require(plain.span)) == ["2026-02-01", "2026-02-28"])
        let period = try Api.decoder.decode(MonthlyPoint.self, from: Data(#"{"month":"2027-01","income":"0","expense":"0","date_from":"2026-12-25","date_to":"2027-01-24"}"#.utf8))
        #expect(days(try #require(period.span)) == ["2026-12-25", "2027-01-24"])
        #expect(period.title != plain.title)
        #expect(period.title.contains("("))
    }

    @Test func theMonthPresetsCompareBudgetPeriods() throws {
        let periods = [try span("2026-09-25", "2026-10-24"), try span("2026-10-25", "2026-11-24"), try span("2026-11-25", "2026-12-24")]
        let this = try #require(ComparePreset.periods(for: .thisMonth, on: "2026-12-01", nowFrom: nil, nowTo: nil, beforeFrom: nil, beforeTo: nil, budgetPeriods: periods))
        #expect([this.now.from, this.before.from] == ["2026-11-25", "2026-10-25"])
        let last = try #require(ComparePreset.periods(for: .lastMonth, on: "2026-12-01", nowFrom: nil, nowTo: nil, beforeFrom: nil, beforeTo: nil, budgetPeriods: periods))
        #expect([last.now.to, last.before.to] == ["2026-11-24", "2026-10-24"])
    }

    @Test func spendingMonthsAreNamedByTheirPeriod() throws {
        let data = CategoryMonths(currency: "MVR", months: ["2027-01"], categories: [
            CategoryMonthRow(categoryId: "f", category: "Food", color: "blue", type: "expense", parent: nil, amounts: ["10"], total: "10"),
        ])
        let periods = [MonthlyPoint(month: "2027-01", income: "0", expense: "10", dateFrom: "2026-12-25", dateTo: "2027-01-24")]
        let stack = try #require(SpendingStack.make(from: data, last: 6, periods: periods))
        #expect(stack.reading(month: stack.months.first, held: nil).caption == periods[0].title)
    }

    @Test func aParentGetsItsSubCategoriesSpendingAndIncomeIsLeftOut() {
        let spend = CategorySpend.byCategory([
            CategoryTotal(categoryId: "food", category: "Food", color: "blue", total: "10.10", type: "expense"),
            CategoryTotal(categoryId: "veg", category: "Veg", color: "blue", total: "0.20", type: "expense", parentId: "food"),
            CategoryTotal(categoryId: "bus", category: "Bus", color: "blue", total: "3", type: "expense", parentId: "travel"),
            CategoryTotal(categoryId: "pay", category: "Pay", color: "blue", total: "99", type: "income"),
        ])
        #expect(spend["food"] == CategorySpend(total: Decimal(string: "10.30") ?? 0, includesChildren: true))
        #expect(spend["veg"] == CategorySpend(total: Decimal(string: "0.20") ?? 0))
        #expect(spend["travel"] == CategorySpend(total: 3, includesChildren: true))
        #expect(spend["pay"] == nil)
    }

    @Test func aCategoryShowsOnlyALimitThatListsIt() throws {
        let budget = try Api.decoder.decode(Budget.self, from: Data(#"""
        {"currency":"MVR","period_start_day":25,"warn_percent":80,"attention":0,"moves":[],
         "period":{"start":"2026-11-25","end":"2026-12-24","is_current":true},
         "totals":{"amount":"0","activity":"0","available":"0","percent":0,"status":"ok"},
         "lines":[{"id":"1","name":"Eating","activity":"50","amount":"100","available":"60","carried":"20","moved_in":"5","moved_out":"15","rollover":true,"percent":45,"status":"ok","categories":[{"id":"food","name":"Food"}]}],
         "fixed_lines":[
          {"id":"2","name":"Old trip","activity":"0","amount":"10","available":"10","percent":0,"status":"ok","state":"ended","start_date":"2026-01-01","end_date":"2026-01-31","categories":[{"id":"bus","name":"Bus"}]},
          {"id":"3","name":"Trip","activity":"5","amount":"40","available":"35","percent":12,"status":"ok","state":"active","start_date":"2026-12-01","end_date":"2026-12-10","categories":[{"id":"bus","name":"Bus"},{"id":"veg","name":"Veg"}]}]}
        """#.utf8))
        let monthly = try #require(CategoryLimit.covering("food", in: budget))
        #expect(monthly.name == "Eating")
        #expect(monthly.total == 110)
        // a sub-category no limit lists shows none, not its parent's
        #expect(CategoryLimit.covering("fruit", in: budget) == nil)
        #expect(CategoryLimit.covering("veg", in: budget)?.name == "Trip")
        // a limit whose dates miss the period is not shown
        #expect(CategoryLimit.covering("bus", in: budget)?.place == 2)
        #expect(CategoryLimit.covering("pay", in: budget) == nil)
    }

    @Test func aSteppedPeriodIsNotSteppedAgainUntilItArrives() {
        let model = DashboardModel()
        #expect(!model.canStepBack)
        model.previousPeriod()
        #expect(model.dates.day == nil)
    }

    @Test func theTransactionsTitleSaysTheDatesFilteredTo() throws {
        let today = try #require(ISODate.date("2026-12-01"))
        var filter = TransactionFilter()
        #expect(filter.titleDates(today: today) == today.titleDate)
        filter.dateFrom = ISODate.date("2026-11-01")
        filter.dateTo = ISODate.date("2026-11-30")
        #expect(filter.titleDates(today: today) == Span.month(containing: try #require(filter.dateFrom)).label())
        filter.dateTo = nil
        #expect(filter.titleDates(today: today).hasPrefix("From "))
    }

    @Test @MainActor func theTransactionsTitleFallsBackWhenNoDayIsAtTheTop() {
        let model = TransactionsModel()
        #expect(model.titleDates == model.filter.titleDates())
        // a day the list no longer holds
        model.topDayID = "2026-11-28"
        #expect(model.titleDates == model.filter.titleDates())
    }

    @Test func aCategorysTransactionsAreNotDatedBeforeItsPeriodsArrive() {
        let filter = CategoryDetailModel().transactionFilter(categoryID: "food")
        #expect(filter.categoryID == "food")
        #expect(filter.dateFrom == nil)
    }
}
