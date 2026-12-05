/// How the Transactions tab is drawn: every day in one list, or one day on a timeline. Remembered on the device.
enum TransactionsLayout: String {
    case list, timeline

    static let key = "transactionsLayout"
}
