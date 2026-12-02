import Testing
@testable import Maalu

struct BudgetAttentionTests {
    @Test func namesWhatIsOverAndWhatIsClose() {
        let attention = BudgetAttention(over: ["Food", "Transport"], close: ["Dining"])
        #expect(!attention.isEmpty)
        #expect(attention.message.contains("Food"))
        #expect(attention.message.contains("Transport"))
        #expect(attention.message.contains("Dining"))
        #expect(attention.message.contains("\n"))
    }

    @Test func nothingToSayWhenEverythingIsOnTrack() {
        let attention = BudgetAttention(over: [], close: [])
        #expect(attention.isEmpty)
        #expect(attention.message.isEmpty)
    }
}
