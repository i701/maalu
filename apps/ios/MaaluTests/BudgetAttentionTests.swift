import Foundation
import Testing
@testable import Maalu

struct BudgetAttentionTests {
    @Test func namesWhatIsOverAndWhatIsClose() {
        let attention = BudgetAttention(over: ["Food", "Transport"], close: ["Dining"])
        #expect(!attention.isEmpty)
        #expect(attention.over == ["Food", "Transport"])
        #expect(attention.close == ["Dining"])
    }

    @Test func nothingToSayWhenEverythingIsOnTrack() {
        #expect(BudgetAttention(over: [], close: []).isEmpty)
    }

    @Test func overComesBeforeCloseAndTheFullestFirst() throws {
        let items = try [item("a", "warning", 90), item("b", "over", 110), item("c", "warning", 95), item("d", "over", 130)]
        #expect(BudgetListItem.urgentFirst(items).map(\.id) == ["d", "b", "c", "a"])
    }

    @Test func whatIsLeftIsWordedByWhetherItIsOver() throws {
        let left = try item("a", "ok", 50, available: 78).leftText
        #expect(left.contains("78") && left.contains("left"))
        #expect(try item("c", "warning", 84, available: 191.5).leftText.contains("191"))
        let over = try item("b", "over", 122, available: -110).leftText
        #expect(over.contains("110") && over.contains("Over"))
    }

    private func item(_ id: String, _ status: String, _ percent: Int, available: Decimal = 10) throws -> BudgetListItem {
        let json = #"{"id":"\#(id)","name":"\#(id)","activity":"0","amount":"100","available":"\#(available)","carried":"0","moved_in":"0","moved_out":"0","rollover":false,"percent":\#(percent),"status":"\#(status)","kind":null,"runs_from":null,"runs_until":null,"categories":[]}"#
        let decoder = JSONDecoder()
        decoder.keyDecodingStrategy = .convertFromSnakeCase
        return BudgetListItem(try decoder.decode(BudgetLine.self, from: Data(json.utf8)))
    }
}
