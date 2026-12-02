import SwiftUI

struct MoneyFlowSection: View {
    let flow: MoneyFlow
    let currency: String
    @State private var showsTable = false
    @State private var isExpanded = false

    var body: some View {
        CardSection {
            AmountRow {
                Text("Total")
            } amount: {
                MoneyText(Decimal(flow.total), currency: currency)
            }
            if showsTable {
                MoneyFlowTable(flow: flow, currency: currency)
            } else {
                MoneyFlowSummary(flow: flow, currency: currency)
            }
            HStack {
                Button(showsTable ? "Biggest" : "Table", systemImage: showsTable ? "chart.bar" : "tablecells", action: toggle)
                Spacer()
                Button("Diagram", systemImage: "arrow.up.left.and.arrow.down.right") { isExpanded = true }
            }
            .buttonStyle(.borderless)
            .font(.app(.subheadline))
            .fullScreenCover(isPresented: $isExpanded) {
                MoneyFlowExpandedView(flow: flow, currency: currency)
            }
        } header: {
            SectionTitle("Money flow")
        }
    }

    private func toggle() {
        showsTable.toggle()
    }
}
