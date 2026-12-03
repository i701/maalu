/// A change asked for with an API key, waiting on the Pending screen. Nothing has changed until a person approves it.
struct Approval: Decodable, Identifiable, Hashable {
    let id: String
    let title: String
    let details: [ApprovalDetail]
    let keyName: String
    let createdAt: String
}
