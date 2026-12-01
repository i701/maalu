import Foundation
import Observation

@MainActor @Observable
final class SettingsModel {
    private(set) var settings: UserSettings?
    private(set) var accounts: [Account] = []
    private(set) var canEmail = false
    /// For the day budget periods start on, which Budget Settings changes.
    private(set) var budget: Budget?
    private(set) var isSendingTest = false
    var testEmailMessage: String?
    private(set) var errorMessage: String?

    func load(using api: Api) async {
        async let meResult: ApiResult<UserSettings> = api.get("users/me")
        async let accountsResult: ApiResult<[Account]> = api.get("accounts")
        async let emailResult: ApiResult<EmailStatus> = api.get("email/status")
        async let budgetResult: ApiResult<Budget> = api.get("budget")
        let (me, accounts, email, budget) = await (meResult, accountsResult, emailResult, budgetResult)
        guard !Task.isCancelled else { return }
        // the account list and email status are extras: the switches stand without them
        if case .ok(let value, _) = accounts { self.accounts = value }
        if case .ok(let value, _) = email { canEmail = value.configured }
        if case .ok(let value, _) = budget { self.budget = value }
        switch me {
        case .ok(let value, _):
            settings = value
            errorMessage = nil
        case .failed(_, let message):
            errorMessage = message
        }
    }

    func sendTestEmail(using api: Api) async {
        guard let email = settings?.email else { return }
        isSendingTest = true
        let result = await api.post("email/test")
        isSendingTest = false
        // a failure carries the mail provider's own reason
        if case .failed(_, let message) = result {
            testEmailMessage = message
        } else {
            testEmailMessage = String(localized: "A test email is on its way to \(email).")
        }
    }

    /// Shows the change at once, asks the server, and puts the old value back with a message if it refuses.
    func save<Value: Encodable & Sendable>(_ key: String, _ value: Value, change: (inout UserSettings) -> Void, using api: Api) async {
        guard let before = settings else { return }
        var after = before
        change(&after)
        settings = after
        let result: ApiResult<UserSettings> = await api.patchJSON("users/me", body: [key: value])
        switch result {
        case .ok(let saved, _):
            settings = saved
            errorMessage = nil
        case .failed(_, let message):
            settings = before
            errorMessage = message
        }
    }
}
