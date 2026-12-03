import SwiftUI

/// The amount of an income or expense, as a band across the whole width torn along the bottom like the detail's receipt (`ReceiptShape`).
struct TransactionTypeSection: View {
    @Bindable var model: TransactionFormModel
    var isAmountFocused: FocusState<Bool>.Binding

    var body: some View {
        Section {
            Group {
                if model.draft.hasItems {
                    AmountRow { Text("Amount") } amount: { MoneyText(model.draft.itemsTotal, currency: model.currency) }
                        .foregroundStyle(.secondary)
                        .padding(.vertical, 16)
                } else {
                    BigAmountField(value: $model.draft.amount, currency: model.currency, isFocused: isAmountFocused)
                }
            }
            .listRowBackground(ReceiptShape(cornerRadius: 0).fill(Color.surface))
        }
        .listRowSeparator(.hidden)
        .listSectionMargins(.horizontal, 0)
        .listSectionMargins(.top, 0)
        // the account follows closely: the torn edge already parts the two
        .listSectionSpacing(16)
    }
}
