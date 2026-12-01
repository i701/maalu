import SwiftUI

/// In and out of the account in the current budget period.
struct AccountPeriodSection: View {
    let totals: TransactionTotals
    let period: Span

    var body: some View {
        Section(period.isCalendarMonth ? String(localized: "This month") : period.label()) {
            AmountRow { Text("In") } amount: { MoneyText(totals.income, currency: totals.currency) }
            AmountRow { Text("Out") } amount: { MoneyText(totals.expense, currency: totals.currency) }
        }
    }
}
