import SwiftUI

struct CashFlowSection: View {
    let months: [MonthlyPoint]
    let currency: String
    @State private var range = CashFlowRange.sixMonths

    var body: some View {
        CardSection {
            RangeTrack(title: "Range", options: CashFlowRange.allCases, selection: $range) { String(localized: $0.title) }
            CashFlowChart(months: shown.map(\.point))
            if let latest = months.last {
                Text(latest.title)
                    .font(.app(.subheadline))
                    .foregroundStyle(.secondary)
                LabeledContent("Income") { MoneyText(latest.incomeValue, currency: currency) }
                LabeledContent("Spent") { MoneyText(latest.expenseValue, currency: currency) }
                LabeledContent("Kept") { MoneyText(latest.kept, currency: currency) }
            }
            VStack(alignment: .leading) {
                Text("Kept each month").font(.app(.headline))
                KeptChart(months: shown)
            }
            if shown.count > 1, let first = shown.first?.point.start, let last = shown.last {
                VStack(alignment: .leading) {
                    Text("Kept in total").font(.app(.headline))
                    KeptTotalChart(months: shown)
                }
                AmountRow {
                    Text("Since \(first, format: .dateTime.month(.wide).year())")
                } amount: {
                    MoneyText(last.running, currency: currency)
                }
            }
            CardLink(value: DashboardRoute.cashFlowTable(months: range.rawValue)) { Text("Show as Table") }
        } header: {
            SectionTitle("Cash flow")
        }
    }

    private var shown: [KeptMonth] {
        KeptMonth.months(from: months.suffix(range.rawValue))
    }
}
