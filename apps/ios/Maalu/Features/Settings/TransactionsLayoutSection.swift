import SwiftUI

struct TransactionsLayoutSection: View {
    @AppStorage(TransactionsLayout.key) private var layout = TransactionsLayout.list

    var body: some View {
        Section {
            Picker("View", selection: $layout) {
                Text("List").tag(TransactionsLayout.list)
                Text("Timeline").tag(TransactionsLayout.timeline)
            }
        } header: {
            Text("Transactions")
        } footer: {
            Text("List shows every day together. Timeline shows one day at a time, in order of time. Kept on this device.")
        }
    }
}
