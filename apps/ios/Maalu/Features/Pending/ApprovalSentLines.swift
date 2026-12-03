import SwiftUI

/// Every field the key sent, one line each.
struct ApprovalSentLines: View {
    let details: [ApprovalDetail]

    var body: some View {
        VStack(spacing: 10) {
            ForEach(details) { detail in
                ReceiptLine(label: Text(verbatim: detail.label), value: ApprovalText.value(detail))
            }
        }
    }
}
