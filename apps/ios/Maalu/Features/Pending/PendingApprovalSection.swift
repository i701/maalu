import SwiftUI

/// A change an API key asked for: which key and when, every field it sent, and the two ways to answer.
struct PendingApprovalSection: View {
    let approval: Approval
    let isBusy: Bool
    let onApprove: () -> Void
    let onReject: () -> Void

    var body: some View {
        Section {
            VStack(alignment: .leading, spacing: 2) {
                Text(approval.title).fontWeight(.name)
                Text("Asked by \(approval.keyName) · \(DeviceName.ago(approval.createdAt))")
                    .font(.app(.subheadline))
                    .foregroundStyle(.secondary)
            }
            ForEach(approval.details) { detail in
                LabeledContent(detail.label, value: detail.value)
            }
            Button("Approve", systemImage: "checkmark.circle", action: onApprove)
                .disabled(isBusy)
            Button("Reject", systemImage: "xmark.circle", role: .destructive, action: onReject)
                .disabled(isBusy)
        } footer: {
            Text("Nothing changes until you approve it.")
        }
    }
}
