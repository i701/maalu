import SwiftUI

struct CategoryMetricsSection: View {
    let periods: [CategoryPeriod]
    let currency: String

    var body: some View {
        let record = CategoryPeriod.record(periods)
        let total = periods.reduce(Decimal.zero) { $0 + $1.spent }
        // the period still running would pull the average down
        let finished = CategoryPeriod.finished(periods)
        CardSection {
            if record.of > 0 {
                AmountRow {
                    Text("Within the limit")
                } amount: {
                    Text("\(record.within) of \(record.of) past periods")
                }
            }
            if !finished.isEmpty {
                AmountRow {
                    Text("Average per past period")
                } amount: {
                    MoneyText(finished.reduce(0) { $0 + $1.spent } / Decimal(finished.count), currency: currency)
                }
            }
            AmountRow {
                Text("Spent in \(periods.count) periods")
            } amount: {
                MoneyText(total, currency: currency)
            }
        } header: {
            SectionTitle("Over time")
        }
    }
}
