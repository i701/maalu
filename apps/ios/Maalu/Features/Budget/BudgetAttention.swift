import Foundation

/// The limits that need a look this period: the ones over and the ones close to it, by name.
struct BudgetAttention {
    let over: [String]
    let close: [String]

    init(over: [String], close: [String]) {
        self.over = over
        self.close = close
    }

    init(lines: [BudgetLine]) {
        self.init(over: lines.filter { $0.status == "over" }.map(\.name), close: lines.filter { $0.status == "warning" }.map(\.name))
    }

    var isEmpty: Bool { over.isEmpty && close.isEmpty }

    var message: String {
        [
            over.isEmpty ? nil : String(localized: "Over the limit: \(over.formatted())"),
            close.isEmpty ? nil : String(localized: "Close to the limit: \(close.formatted())"),
        ]
        .compactMap { $0 }
        .joined(separator: "\n")
    }
}
