import SwiftUI

struct AccountRow: View {
    let account: Account
    let baseCurrency: String?
    let trend: [Double]?
    let statement: CardStatement?

    private var isForeign: Bool { Money.decimal(account.exchangeRate) != 1 }

    var body: some View {
        HStack(spacing: 12) {
            AccountAvatar(account: account)
            AmountRow(alignment: .center) {
                VStack(alignment: .leading, spacing: 2) {
                    HStack(spacing: 8) {
                        Text(account.name)
                            .font(.app(.subheadline).weight(.semibold))
                            .lineLimit(2)
                        // a bank with a logo is already the avatar
                        if let bank = account.bank, BankBrand(bank: bank) == nil {
                            AccountBankChip(bank: bank)
                        }
                    }
                    if let number = account.accountNumber {
                        Text(number)
                            .font(.app(.footnote))
                            .foregroundStyle(.secondary)
                            .lineLimit(1)
                    }
                    if let statement {
                        Text(CardStatementText.line(statement))
                            .font(.app(.footnote))
                            .foregroundStyle(statement.state == .overdue ? Color.red : Color.secondary)
                    }
                    if let usage = CreditUsage(balance: account.balance, limit: account.creditLimit) {
                        CreditUsageBar(usage: usage, currency: account.currency)
                    }
                }
            } amount: {
                VStack(alignment: .trailing, spacing: 2) {
                    MoneyText(account.balance, currency: account.currency)
                        .font(.app(.subheadline))
                        .foregroundStyle(account.balance.hasPrefix("-") ? Color.red : Color.primary)
                    if isForeign, let baseCurrency {
                        HStack(spacing: 3) {
                            Text(verbatim: "≈")
                                .accessibilityLabel("About")
                            MoneyText(account.baseBalance, currency: baseCurrency)
                        }
                        .font(.app(.caption))
                        .foregroundStyle(.secondary)
                    }
                    if let trend, trend.count > 1 {
                        AccountSparkline(values: trend)
                    }
                }
            }
        }
    }
}
