import SwiftUI

/// How much of the limit covering a category is used. A limit covers several categories, so this is the limit's figure; the ring stops at full.
struct CategoryLimitRing: View {
    let limit: CategoryLimit
    let currency: String
    @ScaledMetric private var size = 38.0

    /// Amber, orange and red are left out: they mean "getting close".
    private static let hues = ["pink", "blue", "violet", "green", "lime", "slate"]

    private var color: Color {
        limit.status == "ok" ? Color(accent: Self.hues[limit.place % Self.hues.count]) : Color(budgetStatus: limit.status)
    }

    var body: some View {
        ZStack {
            Circle().inset(by: 2).stroke(color.opacity(0.18), lineWidth: 4)
            Circle()
                .inset(by: 2)
                .trim(from: 0, to: min(Double(limit.percent) / 100, 1))
                .stroke(color, style: StrokeStyle(lineWidth: 4, lineCap: .round))
                .rotationEffect(.degrees(-90))
            Text("\(limit.percent)%")
                .font(.caption2)
                .numericFont()
                .minimumScaleFactor(0.6)
                .padding(5)
        }
        .frame(width: size, height: size)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("\(limit.name) limit: \(money(Money.decimal(limit.activity) ?? 0)) of \(money(limit.total)), \(limit.percent)%, \(String(localized: BudgetStatus.title(limit.status)))")
    }

    private func money(_ amount: Decimal) -> String {
        MoneyFormat.string(amount, currency: currency)
    }
}
