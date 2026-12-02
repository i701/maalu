import Foundation
import Testing
@testable import Maalu

struct CategoriesTests {
    private func categoryJSON(
        id: String = "1",
        name: String = "Groceries",
        color: String = "green",
        kind: String? = nil,
        effectiveKind: String? = nil,
        isSalary: Bool = false,
        parentId: String? = nil,
        parent: String? = nil,
        childCount: Int = 0,
        transactionCount: Int = 3,
        subscriptionCount: Int = 0
    ) -> String {
        let null = "null"
        return #"""
        {"id":"\#(id)","name":"\#(name)","color":"\#(color)","kind":\#(kind.map { "\"\($0)\"" } ?? null),
         "effective_kind":\#(effectiveKind.map { "\"\($0)\"" } ?? null),"is_salary":\#(isSalary),
         "parent_id":\#(parentId.map { "\"\($0)\"" } ?? null),"parent":\#(parent.map { "\"\($0)\"" } ?? null),
         "child_count":\#(childCount),"created_at":"2026-11-12T00:00:00Z","transaction_count":\#(transactionCount),
         "subscription_count":\#(subscriptionCount),"budget_line_count":0}
        """#
    }

    private func category(from json: String) throws -> Maalu.Category {
        try Api.decoder.decode(Maalu.Category.self, from: Data(json.utf8))
    }

    private func categories() throws -> [Maalu.Category] {
        [
            try category(from: categoryJSON(id: "food", name: "Food", color: "green", kind: "need", effectiveKind: "need", childCount: 1, transactionCount: 5)),
            try category(from: categoryJSON(id: "groceries", name: "Groceries", color: "lime", parentId: "food", parent: "Food", transactionCount: 3)),
            try category(from: categoryJSON(id: "salary", name: "Salary", color: "green", isSalary: true, transactionCount: 2)),
            try category(from: categoryJSON(id: "fun", name: "Fun", color: "orange", kind: "want", effectiveKind: "want")),
        ]
    }

    private func body(_ request: some Encodable) throws -> [String: Any] {
        let data = try JSONEncoder().encode(request)
        return try #require(try JSONSerialization.jsonObject(with: data) as? [String: Any])
    }

    @Test func theTreeShowsSubCategoriesOnlyWhenOpenOrFound() throws {
        let all = try categories()
        #expect(CategoryTreeRow.rows(all, open: []).map(\.id) == ["food", "salary", "fun"])
        #expect(CategoryTreeRow.rows(all, open: ["food"]).map(\.id) == ["food", "groceries", "salary", "fun"])
        let found = CategoryTreeRow.rows(all, open: [], search: "grocer")
        #expect(found.map(\.id) == ["food", "groceries"])
        #expect(found.map(\.isChild) == [false, true])
        #expect(CategoryTreeRow.rows(all, open: [], search: "nothing").isEmpty)
        // a sub-category whose parent is missing is not lost
        #expect(CategoryTreeRow.rows([all[1]], open: []).map(\.id) == ["groceries"])
    }

    @Test func aFamilyIsOneTileWithEachSharedLimitOnce() throws {
        let all = try categories()
        let rows = CategoryTreeRow.rows(all, open: ["food"])
        let shared = CategoryLimit(name: "x", activity: "1", total: 2, percent: 50, status: "ok", place: 0, isShared: true)
        let families = CategoryFamily.split(rows) { $0.id == "fun" ? nil : shared }
        #expect(families.map { $0.rows.map(\.id) } == [["food", "groceries"], ["salary"], ["fun"]])
        #expect(families.map(\.sharedLimits.count) == [1, 1, 0])
    }

    @Test func aParentAndItsOpenSubCategoriesAreTilesOfTheirOwn() throws {
        let all = try categories()
        let shared = CategoryLimit(name: "x", activity: "1", total: 2, percent: 50, status: "ok", place: 0, isShared: true)
        // opening a parent leaves its own tile as it was
        let closed = try #require(CategoryFamily.split(CategoryTreeRow.rows(all, open: [])) { _ in nil }.first)
        let open = try #require(CategoryFamily.split(CategoryTreeRow.rows(all, open: ["food"])) { _ in nil }.first)
        #expect(closed.slot(of: "food", isFirstFamily: true, isLastFamily: false) == open.slot(of: "food", isFirstFamily: true, isLastFamily: false))
        #expect(open.slot(of: "groceries", isFirstFamily: true, isLastFamily: false) == CategoryFamily.TileSlot(isFirst: false, isLast: false, startsTile: true, endsTile: true))
        // a shared limit closes the last tile: the parent's when closed, the sub-categories' when open
        let closedShared = try #require(CategoryFamily.split(CategoryTreeRow.rows(all, open: [])) { _ in shared }.first)
        let openShared = try #require(CategoryFamily.split(CategoryTreeRow.rows(all, open: ["food"])) { _ in shared }.first)
        #expect(!closedShared.slot(of: "food", isFirstFamily: true, isLastFamily: true).endsTile)
        #expect(openShared.slot(of: "food", isFirstFamily: true, isLastFamily: true).endsTile)
        #expect(!openShared.slot(of: "groceries", isFirstFamily: true, isLastFamily: true).endsTile)
        #expect(openShared.sharedSlot(isLastFamily: true, isLastLimit: true) == CategoryFamily.TileSlot(isFirst: false, isLast: true, startsTile: false, endsTile: true))
    }

    @Test func columnFiguresDropCentsAndShortenWhenAsked() {
        #expect(MoneyFormat.column(Decimal(string: "1674.40") ?? 0, short: false) == 1674.formatted(.number))
        #expect(MoneyFormat.column(999, short: true) == "999")
    }

    @Test func theGaugeMergesTheSmallestAndNeverOverflows() throws {
        let lines = try ["10", "50", "0", "40", "-5", "30", "20", "5"].enumerated().map { index, activity in
            try Api.decoder.decode(BudgetLine.self, from: Data(#"""
            {"id":"\#(index)","name":"L\#(index)","activity":"\#(activity)","amount":"100","available":"0","carried":"0","moved_in":"0","moved_out":"0","rollover":false,"percent":0,"status":"ok","categories":[]}
            """#.utf8))
        }
        let segments = LimitGaugeSegment.segments(from: lines)
        #expect(segments.map(\.id) == ["1", "3", "5", "6", LimitGaugeSegment.otherID])
        #expect(segments.map(\.amount) == [50, 40, 30, 20, 15])
        let last = try #require(LimitGaugeSegment.spans(segments, total: 310).last)
        #expect(abs(last.lowerBound - 140.0 / 310) < 1e-9)
        #expect(last.upperBound == 0.5)
        // past the total the pieces fill the gauge exactly
        #expect(LimitGaugeSegment.spans(segments, total: 100).last?.upperBound == 1)
        #expect(LimitGaugeSegment.spans([], total: 0).isEmpty)
    }

    @Test func historyTakesInSubCategoriesAndJudgesOnlyFinishedPeriods() throws {
        let all = try categories()
        let months = [MonthlyPoint(month: "2026-11", income: "0", expense: "0"), MonthlyPoint(month: "2026-12", income: "0", expense: "0")]
        let spending = try Api.decoder.decode(CategoryMonths.self, from: Data(#"""
        {"currency":"MVR","months":["2026-11","2026-12"],"categories":[
         {"category_id":"food","category":"Food","color":"green","type":"expense","parent":null,"amounts":["10","1"],"total":"11"},
         {"category_id":"groceries","category":"Groceries","color":"lime","type":"expense","parent":"Food","amounts":["20","2"],"total":"22"},
         {"category_id":"fun","category":"Fun","color":"orange","type":"expense","parent":null,"amounts":["99","99"],"total":"198"}]}
        """#.utf8))
        let history = CategoryPeriod.history(of: all[0], months: months, spending: spending, budgets: [:])
        #expect(history.map(\.spent) == [30, 3])
        #expect(history.allSatisfy { $0.limit == nil })

        let now = try #require(ISODate.date("2026-12-10"))
        let over = CategoryLimit(name: "x", activity: "2", total: 1, percent: 200, status: "over", place: 0)
        let judged = history.map { CategoryPeriod(id: $0.id, span: $0.span, spent: $0.spent, limit: over) }
        #expect(CategoryPeriod.record(judged, now: now) == (0, 1))
        let empty = CategoryPeriod(id: "2026-10", span: history[0].span, spent: 0, limit: CategoryLimit(name: "x", activity: "0", total: 1, percent: 0, status: "ok", place: 0))
        #expect(CategoryPeriod.record([empty] + judged, now: now) == (0, 1))
    }

    @Test func aTubeIsFilledToItsLimitAndBreaksOutWhenOver() throws {
        let span = try #require(Span(from: "2026-11-01", to: "2026-11-30"))
        func heights(_ spent: Decimal, limit: Decimal?) -> CategoryTubeHeights {
            let limit = limit.map { CategoryLimit(name: "x", activity: "\(spent)", total: $0, percent: 0, status: "ok", place: 0) }
            return CategoryTubeHeights(CategoryPeriod(id: "2026-11", span: span, spent: spent, limit: limit), biggest: 200)
        }
        let half = heights(50, limit: 100)
        #expect(half.fill == CategoryTubeHeights.tube / 2)
        #expect(half.overflow == 0)
        let far = heights(900, limit: 100)
        #expect(far.fill == CategoryTubeHeights.tube)
        #expect(far.overflow == CategoryTubeHeights.headroom)
        #expect(heights(1, limit: 1000).fill == CategoryTubeHeights.fillWidth)
        #expect(heights(0, limit: 100).fill == 0)
        #expect(heights(100, limit: nil).fill == CategoryTubeHeights.tube / 2)
        #expect(heights(5, limit: 0).overflow == CategoryTubeHeights.headroom)
    }

    @Test func familiesWithALimitAnywhereComeFirstAndStayTogether() throws {
        let all = try categories()
        let closed = CategoryTreeRow.rows(all, open: [])
        // only the sub-category is limited, yet its closed parent moves up with it
        let groups = CategoryGroup.split(closed, categories: all) { $0.id == "groceries" || $0.id == "fun" }
        #expect(groups.map(\.hasLimits) == [true, false])
        #expect(groups.map { $0.rows.map(\.id) } == [["food", "fun"], ["salary"]])
        let open = CategoryGroup.split(CategoryTreeRow.rows(all, open: ["food"]), categories: all) { $0.id == "food" }
        #expect(open.first?.rows.map(\.id) == ["food", "groceries"])
        #expect(CategoryGroup.split(closed, categories: all) { _ in false }.map(\.hasLimits) == [false])
    }

    @Test func theColourDialReadsThePieceByAngle() {
        let size = CGSize(width: 280, height: 157)
        func index(_ x: Double, _ y: Double, chosen: Int? = nil) -> Int {
            ColorDial.index(at: CGPoint(x: x, y: y), in: size, chosen: chosen)
        }
        #expect(index(17, 140) == 0)
        #expect(index(130, 17) == 3)
        #expect(index(150, 17) == 4)
        #expect(index(263, 140) == 7)
        // dragged below the ends
        #expect(index(0, 300) == 0)
        #expect(index(280, 300) == 7)
        // choosing a piece keeps it under the finger
        for x in stride(from: 20.0, through: 260, by: 10) {
            for before in ColorDial.names.indices {
                let first = index(x, 40, chosen: before)
                #expect(index(x, 40, chosen: first) == first)
            }
        }
    }

    @Test func theChosenColourIsLonger() {
        let slots = ColorDial.slots(chosen: 2)
        #expect(slots.first?.lowerBound == 0)
        #expect(slots.last?.upperBound == 1)
        let lengths = slots.map { $0.upperBound - $0.lowerBound }
        #expect(abs(lengths[2] - 2.5 * lengths[0]) < 1e-9)
    }

    @Test @MainActor func anInheritedKindIsNotAChange() throws {
        let all = [
            try category(from: categoryJSON(id: "salary", name: "Salary")),
            try category(from: categoryJSON(id: "food", name: "Food", kind: "need", effectiveKind: "need", childCount: 1)),
            try category(from: categoryJSON(id: "dining", name: "Dining", effectiveKind: "need", parentId: "food", parent: "Food")),
        ]
        let totals = [CategoryTotal(categoryId: "dining", category: "Dining", color: "blue", total: "10", type: "expense", kind: "need", parentId: "food")]
        let model = SortKindsModel(categories: all, totals: totals)
        #expect(model.changedCount == 0)
        // unsorted families first
        #expect(model.families.map { $0.map(\.id) } == [["salary"], ["food", "dining"]])

        // the parent's new kind reaches the sub-category without changing it
        model.toggle(.want, for: "food")
        #expect(model.effectiveKind(of: "dining") == .want)
        #expect(model.previewTotals?.first?.kind == "want")
        #expect(model.changes().wants == ["food"])
        #expect(model.changedCount == 1)

        model.toggle(.need, for: "dining")
        #expect(model.previewTotals?.first?.kind == "need")
        // pressed again it follows the parent once more
        model.toggle(.need, for: "dining")
        #expect(model.changedCount == 1)
        #expect(model.families.map { $0.map(\.id) } == [["salary"], ["food", "dining"]])
    }

    @Test func decodingMapsTheWireNames() throws {
        let category = try category(from: categoryJSON(kind: "want", effectiveKind: "want", parentId: "food", parent: "Food", childCount: 2, transactionCount: 4, subscriptionCount: 1))
        #expect(category.id == "1")
        #expect(category.name == "Groceries")
        #expect(category.color == "green")
        #expect(category.kind == .want)
        #expect(category.effectiveKind == .want)
        #expect(category.isSalary == false)
        #expect(category.parentId == "food")
        #expect(category.parent == "Food")
        #expect(category.childCount == 2)
        #expect(category.transactionCount == 4)
        #expect(category.subscriptionCount == 1)
    }

    @Test func pathJoinsTheParent() throws {
        let top = try category(from: categoryJSON(name: "Food"))
        #expect(top.path == "Food")
        let child = try category(from: categoryJSON(name: "Groceries", parent: "Food"))
        #expect(child.path == "Food › Groceries")
    }

    @Test func summaryLinesUpKindSalaryAndCounts() throws {
        let salary = try category(from: categoryJSON(name: "Salary", isSalary: true, transactionCount: 2))
        #expect(salary.summary == "Not sorted · Default · pay · 2 transactions")

        let food = try category(from: categoryJSON(name: "Food", kind: "need", effectiveKind: "need", childCount: 1, transactionCount: 5))
        #expect(food.summary == "Need · 1 sub-category · 5 transactions")

        let child = try category(from: categoryJSON(name: "Groceries", parent: "Food", transactionCount: 3))
        #expect(child.summary == "Not sorted · 3 transactions")

        let inherited = try category(from: categoryJSON(name: "Groceries", effectiveKind: "need", parent: "Food", transactionCount: 1, subscriptionCount: 1))
        #expect(inherited.summary == "Need · from Food · 1 transaction · 1 subscription")
    }

    @Test func parentChoicesAreTopLevelOnesOtherThanItself() throws {
        let all = try categories()
        let food = all[0]
        #expect(CategoryLogic.parentChoices(from: all, for: food).isEmpty)
        let groceries = all[1]
        let choices = CategoryLogic.parentChoices(from: all, for: groceries)
        #expect(choices.map(\.id) == ["food", "salary", "fun"])
        #expect(CategoryLogic.parentChoices(from: all, for: nil).map(\.id) == ["food", "salary", "fun"])
    }

    @Test func mergeTargetsAreEveryOtherCategory() throws {
        let all = try categories()
        #expect(CategoryLogic.mergeTargets(from: all, for: all[0]).map(\.id) == ["groceries", "salary", "fun"])
    }

    @Test func requestSendsParentAndKindEvenWhenEmptyAndOmitsAnUnsetColour() throws {
        let body = try self.body(CategoryRequest(name: "Books", color: nil, parentId: nil, kind: .need))
        #expect(body["name"] as? String == "Books")
        #expect(body["color"] == nil)
        #expect(body["parent_id"] is NSNull)
        #expect(body["kind"] as? String == "need")

        let cleared = try self.body(CategoryRequest(name: "Books", color: "lime", parentId: "food", kind: nil))
        #expect(cleared["color"] as? String == "lime")
        #expect(cleared["parent_id"] as? String == "food")
        #expect(cleared["kind"] is NSNull)
    }

    @Test func mergeRequestUsesTheApisSpelling() throws {
        let body = try self.body(MergeRequest(intoId: "food"))
        #expect(body["into_id"] as? String == "food")
    }

    @Test func kindRequestSendsIdsAndAnExplicitNullKind() throws {
        let body = try self.body(CategoryKindRequest(ids: ["1", "2"], kind: nil))
        #expect(body["ids"] as? [String] == ["1", "2"])
        #expect(body["kind"] is NSNull)

        let set = try self.body(CategoryKindRequest(ids: ["1"], kind: .want))
        #expect(set["kind"] as? String == "want")
    }

    @Test @MainActor func sortChangesGroupByTheNewKind() throws {
        let model = SortKindsModel(categories: try categories())
        #expect(model.changedCount == 0)

        model.choices[0].kind = nil // Food: need -> cleared
        model.choices[1].kind = .need // Groceries: unsorted -> need
        model.choices[3].kind = .want // Fun: want -> want (unchanged)
        let changes = model.changes()
        #expect(changes.cleared == ["food"])
        #expect(changes.needs == ["groceries"])
        #expect(changes.wants.isEmpty)
        #expect(model.changedCount == 2)
    }
}
