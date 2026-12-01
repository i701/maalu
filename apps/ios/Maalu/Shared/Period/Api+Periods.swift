import Foundation

extension Api {
    /// A `get` about dates: nil, and nothing asked, when there are none.
    func get<T: Decodable>(_ path: String, ifAsked query: [URLQueryItem]?) async -> ApiResult<T>? {
        guard let query else { return nil }
        return await get(path, query: query)
    }

    /// The last `months` budget periods ending with the one `day` is in, oldest first, with what came in and went out.
    func periods(to day: Date, months: Int = 1) async -> ApiResult<MonthlyStats> {
        await get("stats/monthly", query: [
            URLQueryItem(name: "months", value: String(months)),
            URLQueryItem(name: "to", value: ISODate.string(day)),
            URLQueryItem(name: "periods", value: "true"),
        ])
    }
}
