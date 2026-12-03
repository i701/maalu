import SwiftUI

/// The amount as the big figure of the form, centred, with its currency above it in muted text: the thing you came to enter. A tap anywhere on it starts typing.
struct BigAmountField: View {
    @Binding var value: Decimal?
    let currency: String
    var isFocused: FocusState<Bool>.Binding

    var body: some View {
        VStack(spacing: 4) {
            Text(currency)
                .font(.app(.footnote).weight(.medium))
                .foregroundStyle(.secondary)
            DecimalField("0", value: $value)
                .font(.app(.largeTitle).weight(value == nil ? .quiet : .figure))
                .multilineTextAlignment(.center)
                .minimumScaleFactor(0.6)
                .focused(isFocused)
        }
        .frame(maxWidth: .infinity)
        .padding(.vertical, 16)
        .contentShape(.rect)
        .onTapGesture { isFocused.wrappedValue = true }
    }
}
