import SwiftUI

/// The few biggest places the money went, each with its share of the total as an inset bar; what was saved is the one blue one. All of them are one block of the card, close together. The diagram is behind a tap.
struct MoneyFlowSummary: View {
    let flow: MoneyFlow
    let currency: String

    private static let rows = 5

    private var uses: [MoneyFlow.Node] {
        flow.nodes.filter { $0.column == 2 }.sorted { $0.value > $1.value }.prefix(Self.rows).map { $0 }
    }

    var body: some View {
        VStack(spacing: 12) {
            ForEach(uses) { node in
                VStack(alignment: .leading, spacing: 5) {
                    AmountRow {
                        Text(node.label)
                    } amount: {
                        MoneyText(Decimal(node.value), currency: currency)
                    }
                    .font(.app(.subheadline))
                    InsetBar(value: node.value / max(flow.total, node.value))
                        .tint(node.kind == .saved ? Color.brand : Color.secondary)
                }
            }
        }
    }
}
