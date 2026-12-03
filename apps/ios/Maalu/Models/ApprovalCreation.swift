/// A category, vendor or tag approving would make, by name.
struct ApprovalCreation: Decodable, Hashable {
    /// "category", "vendor" or "tag".
    let kind: String
    let name: String
}
