import Foundation

/// What a request says on screen, to the web's rules (`lib/approvals.ts`).
enum ApprovalText {
    /// What a key asks for, as a person would say it. The API's title is the fallback for anything without a transaction preview.
    static func headline(_ approval: Approval) -> String {
        guard let type = approval.preview?.type else { return approval.title }
        switch approval.title {
        case "Create transaction":
            return switch type {
            case .expense: String(localized: "Add an expense")
            case .income: String(localized: "Add income")
            case .transfer: String(localized: "Add a transfer")
            }
        case "Post planned transaction":
            return switch type {
            case .expense: String(localized: "Mark as paid")
            case .income: String(localized: "Mark as received")
            case .transfer: String(localized: "Mark as done")
            }
        case "Update transaction":
            return String(localized: "Change a transaction")
        default:
            return approval.title
        }
    }

    /// When it was asked, as the line above it says: "Today 1:15 AM", a weekday within the last week, the date before that.
    static func askedAt(_ iso: String, now: Date = .now, calendar: Calendar = .current) -> String {
        guard let date = ISODate.instant(iso) else { return iso }
        var style = Date.FormatStyle(locale: Locale(identifier: "en_US"), calendar: calendar, timeZone: calendar.timeZone)
        let time = date.formatted(style.hour().minute())
        let days = calendar.dateComponents([.day], from: calendar.startOfDay(for: date), to: calendar.startOfDay(for: now)).day ?? 0
        switch days {
        case ...0: return String(localized: "Today \(time)")
        case 1: return String(localized: "Yesterday \(time)")
        case 2..<7: style = style.weekday(.wide)
        default: style = style.day().month(.abbreviated)
        }
        return "\(date.formatted(style)) \(time)"
    }

    /// Names what approving would also make, so a typo is caught before it becomes a category.
    static func createsNote(_ approval: Approval) -> String? {
        guard !approval.creates.isEmpty else { return nil }
        let parts = approval.creates.map { "the \($0.kind) “\($0.name)”" }
        return String(localized: "Also adds \(parts.formatted(.list(type: .and))). Check the spelling before you approve.")
    }

    /// A sent value as the app writes it: "bank_transfer" as "Bank transfer", a date or time field formatted. Anything else is shown as it was sent.
    static func value(_ detail: ApprovalDetail) -> String {
        let label = detail.label.lowercased()
        if label == "type", let type = TransactionType(rawValue: detail.value) { return String(localized: type.title) }
        if label == "payment method", let method = PaymentMethod(rawValue: detail.value) { return String(localized: method.title) }
        if label.hasSuffix("date"), let date = ISODate.date(detail.value) { return date.formatted(.dateTime.day().month(.abbreviated).year()) }
        if label.hasSuffix("time"), detail.value.wholeMatch(of: /\d{2}:\d{2}(:\d{2})?/) != nil { return String(detail.value.prefix(5)) }
        if ["kind", "group", "status", "interval unit"].contains(label), detail.value.wholeMatch(of: /[a-z_]+/) != nil {
            let words = detail.value.replacing("_", with: " ")
            return words.prefix(1).uppercased() + words.dropFirst()
        }
        return detail.value
    }
}
