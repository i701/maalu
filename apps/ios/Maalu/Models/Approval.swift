/// A change asked for with an API key, waiting on the Pending screen. Nothing has changed until a person approves it.
struct Approval: Decodable, Identifiable, Hashable {
    let id: String
    let title: String
    let method: String
    let details: [ApprovalDetail]
    /// The transaction as approving would make or leave it, when the change touches exactly one.
    let preview: Transaction?
    /// What approving would also make along the way, found by name and not there yet.
    let creates: [ApprovalCreation]
    let keyName: String
    let createdAt: String

    /// A new transaction can be changed in the form before it is approved. Not a refund: the form has no place for what it refunds, so saving it would make plain income.
    var isEditable: Bool {
        method == "POST" && title == "Create transaction" && preview != nil && preview?.refundOf == nil
    }
}
