import SwiftUI

/// A place on the thread, joined to its neighbours: a transaction's shows which way the money went, in its category's colour; an empty hour's is a dot.
struct TimelineNode: View {
    let transaction: Transaction?
    let joinsAbove: Bool
    let joinsBelow: Bool

    static let size: CGFloat = 32

    var body: some View {
        VStack(spacing: 4) {
            thread.opacity(joinsAbove ? 1 : 0)
            if let transaction {
                Image(systemName: systemImage(transaction.type))
                    .font(.footnote.bold())
                    .foregroundStyle(transaction.tint)
                    .shadow(color: transaction.tint.opacity(0.9), radius: 4)
                    .frame(width: Self.size, height: Self.size)
                    .background { Circle().fill(transaction.tint.opacity(0.22)).blur(radius: 2) }
            } else {
                Circle()
                    .fill(Color.brand.opacity(0.5))
                    .frame(width: 6, height: 6)
            }
            thread.opacity(joinsBelow ? 1 : 0)
        }
        .frame(width: Self.size)
        .accessibilityHidden(true)
    }

    private var thread: some View {
        // square ends, so one row's thread runs into the next's
        Rectangle()
            .fill(Color.brand.opacity(0.35))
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
