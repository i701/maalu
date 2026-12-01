import SwiftUI

/// The search pill under the summary, drawn like the Transactions screen's.
struct CategorySearchField: View {
    @Binding var text: String
    @ScaledMetric private var rowHeight = 32.0

    var body: some View {
        HStack(spacing: 10) {
            Image(systemName: "magnifyingglass")
                .foregroundStyle(.secondary)
                .accessibilityHidden(true)
            TextField("Search categories", text: $text)
                .submitLabel(.search)
                .autocorrectionDisabled()
                .textInputAutocapitalization(.never)
            if !text.isEmpty {
                Button("Clear", systemImage: "xmark.circle.fill", action: clear)
                    .labelStyle(.iconOnly)
                    .foregroundStyle(.secondary)
                    .buttonStyle(.borderless)
            }
        }
        .frame(minHeight: rowHeight)
        .padding(.horizontal, Spacing.card)
        .padding(.vertical, 8)
        .card(radius: 20)
    }

    private func clear() {
        text = ""
    }
}
