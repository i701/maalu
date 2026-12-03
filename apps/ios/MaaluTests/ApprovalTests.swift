import Foundation
import Testing
@testable import Maalu

@MainActor
struct ApprovalTests {
    private func approval(title: String = "Create transaction", method: String = "POST", subscription: String = "null") throws -> Approval {
        try Api.decoder.decode(Approval.self, from: Data(#"""
        {"id":"r","title":"\#(title)","method":"\#(method)","key_name":"Agent","created_at":"2026-12-04T01:00:00Z",
         "details":[{"label":"Payment method","value":"bank_transfer"}],"creates":[{"kind":"category","name":"Snacks"}],
         "preview":{"id":"p","type":"expense","amount":"15.0000","to_amount":null,"currency":"USD","exchange_rate":"15.42000000","base_amount":"231.3000",
         "category":"Snacks","description":"Soft drinks","transaction_date":"2026-12-04","transaction_time":"09:00:00","planned":true,"payment_method":"bank_transfer",
         "account":null,"to_account":null,"vendor":null,"card":null,"subscription":\#(subscription),"tags":[],
         "refund_of":null,"refunded_amount":"0","splits":[],"adjustment":false}}
        """#.utf8))
    }

    @Test func aRequestReadsAsAPersonWouldSayIt() throws {
        let request = try approval()
        #expect(ApprovalText.headline(request) == "Add an expense")
        #expect(ApprovalText.createsNote(request)?.contains("the category “Snacks”") == true)
        #expect(ApprovalText.value(request.details[0]) == "Bank transfer")
        #expect(ApprovalText.value(ApprovalDetail(label: "Transaction time", value: "09:00:00")) == "09:00")
        #expect(ApprovalText.value(ApprovalDetail(label: "Description", value: "2026-12-04")) == "2026-12-04")
    }

    @Test func theDividerSaysWhenItWasAsked() throws {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = try #require(TimeZone(identifier: "UTC"))
        let now = try #require(ISODate.instant("2026-12-04T12:00:00Z"))
        func asked(_ iso: String) -> String { ApprovalText.askedAt(iso, now: now, calendar: calendar).replacing("\u{202F}", with: " ") }
        #expect(asked("2026-12-04T01:15:00.123456Z") == "Today 1:15 AM")
        #expect(asked("2026-12-03T19:03:00Z") == "Yesterday 7:03 PM")
        #expect(asked("2026-12-01T19:03:00Z") == "Tuesday 7:03 PM")
        #expect(asked("2026-11-20T19:03:00Z") == "Nov 20 7:03 PM")
    }

    @Test func onlyANewTransactionCanBeEdited() throws {
        #expect(try approval().isEditable)
        #expect(try !approval(title: "Update transaction", method: "PATCH").isEditable)
    }

    @Test func anEditedRequestKeepsWhatTheFormHasNoFieldFor() throws {
        let model = TransactionFormModel(revising: try approval(subscription: #"{"id":"s","name":"Plan"}"#))
        #expect(!model.isNewEntry)
        #expect(model.draft.planned)
        let sent = try #require(try JSONSerialization.jsonObject(with: JSONEncoder().encode(model.revisedRequest())) as? [String: Any])
        #expect(sent["subscription_id"] as? String == "s")
        #expect(sent["planned"] as? Bool == true)
        #expect(sent["transaction_time"] as? String != nil)
    }
}
