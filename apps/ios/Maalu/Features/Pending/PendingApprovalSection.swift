import SwiftUI

/// The changes API keys asked for, one ticket after another, each under a line saying when it was asked.
struct PendingApprovalSection: View {
    let approvals: [Approval]
    let isBusy: Bool
    let onApprove: (Approval) -> Void
    let onReject: (Approval) -> Void
    let onEdit: (Approval) -> Void

    var body: some View {
        Section {
            ForEach(approvals) { approval in
                VStack(spacing: 12) {
                    ApprovalDivider(title: ApprovalText.askedAt(approval.createdAt))
                    ApprovalReceipt(approval: approval)
                    Text("Nothing changes until you approve it.")
                        .sectionFootnote()
                    ApprovalButtons(
                        isBusy: isBusy,
                        onApprove: { onApprove(approval) },
                        onReject: { onReject(approval) },
                        onEdit: approval.isEditable ? { onEdit(approval) } : nil
                    )
                    .padding(.vertical, 4)
                }
            }
        }
        // full width with its own insets, as the transaction's receipt, so the pills' glass shadow is not cut
        .listSectionMargins(.horizontal, 0)
        .listRowInsets(EdgeInsets(top: 8, leading: Spacing.row, bottom: 8, trailing: Spacing.row))
        .listRowBackground(Color.clear)
        .listRowSeparator(.hidden)
    }
}

private extension Spacing {
    /// The receipt row's side inset, as on the transaction's detail.
    static let row: CGFloat = 20
}
