import SwiftUI

/// The period's spending and how much of it is in categories not yet sorted into need or want.
struct CategoriesPeriodSection: View {
    let model: CategoriesModel
    let retry: () -> Void

    var body: some View {
        if model.periodFailed {
            Section {
                Button("Couldn't load this period's spending. Try again", systemImage: "arrow.clockwise", action: retry)
            }
        } else if let currency = model.currency, model.totalSpent > 0 {
            Section {
                AmountRow {
                    Text("Spent")
                } amount: {
                    MoneyText(model.totalSpent, currency: currency)
                }
                if let share = model.unsortedShare, share > 0 {
                    AmountRow {
                        Text("Not sorted")
                    } amount: {
                        Text(share, format: .percent.precision(.fractionLength(0)))
                    }
                }
            }
        }
    }
}
