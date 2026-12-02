import Foundation

/// The limits that need a look this period: the ones over and the ones close to it, by name.
struct BudgetAttention {
    let over: [String]
    let close: [String]

    init(over: [String], close: [String]) {
        self.over = over
        self.close = close
    }

    init(items: [BudgetListItem]) {
        self.init(over: items.filter { $0.status == "over" }.map(\.name), close: items.filter { $0.status == "warning" }.map(\.name))
    }

    var isEmpty: Bool { over.isEmpty && close.isEmpty }
}
