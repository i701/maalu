import Foundation
import Testing
@testable import Maalu

@MainActor
struct TimelineTests {
    private func transaction(id: String, time: String?) throws -> Transaction {
        let time = time.map { "\"\($0)\"" } ?? "null"
        return try Api.decoder.decode(Transaction.self, from: Data(#"""
        {"id":"\#(id)","type":"expense","amount":"1","to_amount":null,"currency":"MVR","exchange_rate":"1",
         "base_amount":"1","category":"Food","description":null,"transaction_date":"2026-11-12",
         "transaction_time":\#(time),"planned":false,"payment_method":"cash",
         "account":null,"to_account":null,"vendor":null,"card":null,
         "subscription":null,"tags":[],"refund_of":null,"refunded_amount":"0","splits":[],"adjustment":false}
        """#.utf8))
    }

    @Test func aDayReadsLatestFirstWithTheUntimedLast() throws {
        // the order the API sends: newest first
        let sent = [try transaction(id: "late", time: "18:30:00"), try transaction(id: "none", time: nil), try transaction(id: "early", time: "08:05:00")]
        #expect(TimelineDay.ordered(sent).map(\.id) == ["late", "early", "none"])
    }

    @Test func theRulerRunsHourByHourAroundTheTimedOnes() throws {
        let sent = [
            try transaction(id: "none", time: nil), try transaction(id: "noon", time: "12:30:00"),
            try transaction(id: "second", time: "09:45:00"), try transaction(id: "first", time: "09:05:00"),
        ]
        let ruler = TimelineHour.ruler(TimelineDay.ordered(sent))
        #expect(ruler.map(\.hour) == [13, 12, 11, 10, 9, 8])
        #expect(ruler.map { $0.transactions.map(\.id) } == [[], ["noon"], [], [], ["second", "first"], []])
    }

    @Test func theRulerStaysInsideTheDayAndNeedsATime() throws {
        let edges = [try transaction(id: "a", time: "00:10:00"), try transaction(id: "b", time: "23:50:00")]
        #expect(TimelineHour.ruler(edges).map(\.hour) == Array((0...23).reversed()))
        #expect(TimelineHour.ruler([try transaction(id: "none", time: nil)]).isEmpty)
    }

    @Test func theTimelineHoldsTheFilterToItsDay() {
        let model = TransactionsModel()
        #expect(model.effectiveFilter == TransactionFilter())
        model.isTimeline = true
        #expect(model.effectiveFilter.dateFrom == model.selectedDay)
        #expect(model.effectiveFilter.dateTo == model.selectedDay)
        #expect(model.filter == TransactionFilter())
    }

    @Test func aSearchOrFilteredDatesLookAcrossDays() {
        let model = TransactionsModel()
        model.isTimeline = true
        model.filter.text = "coffee"
        #expect(model.shownDay == nil)
        model.filter = TransactionFilter(dateFrom: .now)
        #expect(model.shownDay == nil)
        model.filter = TransactionFilter(type: .expense)
        #expect(model.shownDay == model.selectedDay)
    }

    @Test func theStripRunsAYearBackAndTwoMonthsAheadThroughToday() {
        let days = TimelineDay.strip()
        #expect(days.count == 426)
        #expect(days[365].id == ISODate.string(.now))
    }
}
