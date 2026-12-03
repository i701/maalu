import SwiftUI

/// Approve, Edit and Reject as the receipt's pills, on one line; they wrap only when the text is too large for it.
struct ApprovalButtons: View {
    let isBusy: Bool
    let onApprove: () -> Void
    let onReject: () -> Void
    let onEdit: (() -> Void)?

    var body: some View {
        ViewThatFits(in: .horizontal) {
            HStack(spacing: 8) { ApprovalPills(onApprove: onApprove, onReject: onReject, onEdit: onEdit) }
            WrapLayout(spacing: 8) { ApprovalPills(onApprove: onApprove, onReject: onReject, onEdit: onEdit) }
        }
        .frame(maxWidth: .infinity)
        .disabled(isBusy)
    }
}
