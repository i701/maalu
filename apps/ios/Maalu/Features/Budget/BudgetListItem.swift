import Foundation

/// What the Budget list needs of a limit, monthly or for set dates: its name, how it stands and where it opens.
struct BudgetListItem: Identifiable {
    let id: String
    let name: String
    /// "ok", "warning" or "over".
    let status: String
    let percent: Int
    let available: Decimal
    let route: BudgetRoute

    init(_ line: BudgetLine) {
        id = line.id
        name = line.name
        status = line.status
        percent = line.percent
        available = Money.decimal(line.available) ?? 0
        route = .line(line.id)
    }

    init(_ line: FixedBudgetLine) {
        id = line.id
        name = line.name
        status = line.status
        percent = line.percent
        available = Money.decimal(line.available) ?? 0
        route = .fixedLine(line.id)
    }

    var needsALook: Bool { status == "over" || status == "warning" }

    var tone: DeltaTone { status == "over" ? .bad : status == "warning" ? .caution : .neutral }

    /// "78 left" or "Over by 110", without cents or a currency: the card above names the currency once.
    /// What is left is rounded down, so a column never promises more than there is.
    var leftText: String {
        available < 0
            ? String(localized: "Over by \(MoneyFormat.column(-available))")
            : String(localized: "\(MoneyFormat.column(Self.roundedDown(available))) left")
    }

    private static func roundedDown(_ value: Decimal) -> Decimal {
        var input = value
        var result = Decimal()
        NSDecimalRound(&result, &input, 0, .down)
        return result
    }

    /// Over the limit first, then close to it, the fullest first within each.
    static func urgentFirst(_ items: [BudgetListItem]) -> [BudgetListItem] {
        items.sorted { left, right in
            let (leftRank, rightRank) = (left.status == "over" ? 0 : 1, right.status == "over" ? 0 : 1)
            return leftRank == rightRank ? left.percent > right.percent : leftRank < rightRank
        }
    }
}
