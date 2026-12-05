import SwiftUI

struct TransactionDetailContent<Quick: View, Actions: View>: View {
    let transaction: Transaction
    let files: TransactionFilesModel
    @ViewBuilder let quickActions: Quick
    @ViewBuilder let actions: Actions

    var body: some View {
        SurfaceList(keepsSections: true) {
            Section {
                TransactionReceiptCard(transaction: transaction)
                // four pills (a planned one) do not fit on a line with their icons, so they wrap
                ViewThatFits(in: .horizontal) {
                    HStack(spacing: 8) { quickActions }
                    WrapLayout(spacing: 8) { quickActions }
                }
                .frame(maxWidth: .infinity)
                .padding(.vertical, 12)
            }
            .listRowBackground(Color.clear)
            .listSectionMargins(.horizontal, 0)
            .listRowInsets(EdgeInsets(top: 4, leading: 20, bottom: 4, trailing: 20))
            .listRowSeparator(.hidden)
            SurfaceSections {
                if !transaction.splits.isEmpty {
                    TransactionItemsList(items: transaction.splits, currency: transaction.currency)
                }
                if let location = transaction.location {
                    TransactionLocationMap(location: location)
                }
                TransactionFilesSection(model: files, canAdd: transaction.deletedAt == nil)
                actions
            }
        }
        // room for the sheet's grabber
        .contentMargins(.top, 24, for: .scrollContent)
        .gradientHeader(.gray)
        .transactionFilesPresentations(files)
    }
}
