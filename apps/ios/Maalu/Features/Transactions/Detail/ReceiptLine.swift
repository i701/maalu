import SwiftUI

/// One line of a receipt: the label muted on the left, the value on the right.
struct ReceiptLine: View {
    let label: Text
    let value: String

    var body: some View {
        HStack(alignment: .firstTextBaseline, spacing: 16) {
            label
                .foregroundStyle(.secondary)
            Spacer(minLength: 0)
            Text(value)
                .multilineTextAlignment(.trailing)
        }
        .font(.app(.subheadline))
        .accessibilityElement(children: .combine)
    }
}
