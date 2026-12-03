import SwiftUI

/// A request as a receipt: what is asked and by whom, then the transaction approving would give, with the sent fields behind a button. Without a single transaction to show, the fields are the receipt.
struct ApprovalReceipt: View {
    let approval: Approval
    @State private var showsSent = false

    var body: some View {
        VStack(spacing: 16) {
            VStack(spacing: 2) {
                Text(ApprovalText.headline(approval))
                    .font(.app(.subheadline).weight(.semibold))
                Text("Asked by \(approval.keyName)")
                    .font(.app(.footnote))
                    .foregroundStyle(.secondary)
            }
            .multilineTextAlignment(.center)
            .accessibilityElement(children: .combine)
            TearLine()
            if let preview = approval.preview {
                TransactionReceiptContent(transaction: preview)
            } else {
                ApprovalSentLines(details: approval.details)
            }
            if let note = ApprovalText.createsNote(approval) {
                WarningBanner(message: note)
            }
            if approval.preview != nil && !approval.details.isEmpty {
                TearLine()
                Button(action: toggleSent) {
                    HStack {
                        Text("What was sent")
                        Spacer()
                        Image(systemName: "chevron.down")
                            .rotationEffect(.degrees(showsSent ? 180 : 0))
                    }
                    .font(.app(.footnote))
                    .foregroundStyle(.secondary)
                    .frame(minHeight: 24)
                    .contentShape(.rect)
                }
                .buttonStyle(.pressableRow)
                .accessibilityValue(showsSent ? "Shown" : "Hidden")
                if showsSent {
                    ApprovalSentLines(details: approval.details)
                }
            }
        }
        .modifier(ReceiptPaper())
    }

    private func toggleSent() {
        showsSent.toggle()
    }
}
