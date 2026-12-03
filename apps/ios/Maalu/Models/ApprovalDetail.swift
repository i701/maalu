/// One field an API key sent, with a name in place of an id ("Account", "BML Current").
struct ApprovalDetail: Decodable, Hashable, Identifiable {
    let label: String
    let value: String

    var id: String { label }
}
