import SwiftUI

/// A place on the thread, joined to its neighbours: a transaction's shows which way the money went, an arrow in green, red or blue on a disc of the thread's own colour; an empty hour's is a dot.
struct TimelineNode: View {
    let transaction: Transaction?
    let joinsAbove: Bool
    let joinsBelow: Bool

    static let size: CGFloat = 32

    @Environment(\.colorScheme) private var scheme

    var body: some View {
        // no spacing, so the thread runs straight into what sits on it
        VStack(spacing: 0) {
            thread.opacity(joinsAbove ? 1 : 0)
            if let transaction {
                let color = transaction.type.moneyColor(scheme)
                Image(systemName: systemImage(transaction.type))
                    .font(.footnote.bold())
                    .foregroundStyle(color)
                    .shadow(color: color.opacity(0.9), radius: 4)
                    .frame(width: Self.size, height: Self.size)
                    .background(threadColor, in: .circle)
            } else {
                Circle()
                    .fill(threadColor)
                    .frame(width: 6, height: 6)
            }
            thread.opacity(joinsBelow ? 1 : 0)
        }
        .frame(width: Self.size)
        .accessibilityHidden(true)
    }

    private var threadColor: Color { .brand.opacity(0.35) }

    private var thread: some View {
        // square ends, so one row's thread runs into the next's
        Rectangle()
            .fill(threadColor)
            .frame(width: 2)
    }

    private func systemImage(_ type: TransactionType) -> String {
        switch type {
        case .income: "arrow.down.left"
        case .expense: "arrow.up.right"
        case .transfer: "arrow.left.arrow.right"
        }
    }
}
