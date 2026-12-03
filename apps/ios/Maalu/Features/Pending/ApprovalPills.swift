import SwiftUI

struct ApprovalPills: View {
    let onApprove: () -> Void
    let onReject: () -> Void
    let onEdit: (() -> Void)?

    var body: some View {
        TransactionActionPill(title: "Approve", systemImage: "checkmark.circle", tint: .success, action: onApprove)
        if let onEdit {
            TransactionActionPill(title: "Edit", systemImage: "pencil", tint: .brand, action: onEdit)
        }
        TransactionActionPill(title: "Reject", systemImage: "xmark.circle", tint: .red, action: onReject)
    }
}
