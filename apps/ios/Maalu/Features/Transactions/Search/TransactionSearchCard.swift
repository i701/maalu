import SwiftUI

/// The top of the transactions list: a Liquid Glass pill, which answers a touch, with the search field and the Filters button; the active filters show as chips you can
/// drop one at a time, and, once the list is narrowed, what the matching rows add up to.
struct TransactionSearchCard: View {
    @Binding var text: String
    @Binding var type: TransactionType?
    @Binding var planned: Bool
    let chips: [TransactionFilterChip]
    let totals: TransactionTotals?
    let filterCount: Int
    let onFilters: () -> Void
    let onRemove: (TransactionFilterChip) -> Void
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    var isFocused: FocusState<Bool>.Binding
    /// A fixed row, tall enough for a token, so the bar keeps its height with or without tokens, a clear button or focus.
    @ScaledMetric private var rowHeight: CGFloat = 32

    var body: some View {
        VStack(spacing: 0) {
            HStack(spacing: 10) {
                Image(systemName: "magnifyingglass")
                    .foregroundStyle(.secondary)
                if let type {
                    TransactionSearchToken(title: String(localized: type.title), tint: type.tint) { self.type = nil }
                }
                if planned {
                    TransactionSearchToken(title: String(localized: "Planned"), tint: .orange) { planned = false }
                }
                TextField("Search", text: $text)
                    .focused(isFocused)
                    .submitLabel(.search)
                    .autocorrectionDisabled()
                    .textInputAutocapitalization(.never)
                if !text.isEmpty {
                    Button("Clear", systemImage: "xmark.circle.fill") { text = "" }
                        .labelStyle(.iconOnly)
                        .foregroundStyle(.secondary)
                }
                Button("Filters", systemImage: "slider.horizontal.3", action: onFilters)
                    .labelStyle(.iconOnly)
                    .font(.app(.title3))
                    .foregroundStyle(filterCount == 0 ? Color.secondary : Color.brand)
            }
            .buttonStyle(.borderless)
            .frame(height: rowHeight)
            .padding(.horizontal, Spacing.card)
            .padding(.vertical, 15)
            .contentShape(.rect)
            .onTapGesture(perform: focus)
            if !chips.isEmpty {
                TransactionFilterChips(chips: chips, onRemove: onRemove)
                    .padding(.bottom, 14)
                    .transition(reveal)
            }
            if let totals {
                TransactionTotalsPanel(totals: totals)
                    .transition(reveal)
            }
        }
        .animation(.smooth(duration: 0.25), value: totals != nil)
        .animation(.smooth(duration: 0.25), value: chips.map(\.id))
        .glassEffect(.regular.interactive(), in: .rect(cornerRadius: pillRadius, style: .circular))
    }

    private func focus() {
        isFocused.wrappedValue = true
    }

    /// Half the field row's height, so the bar is a pill and stays that round when chips and totals grow it.
    private var pillRadius: CGFloat { (rowHeight + 30) / 2 }

    /// Chips and totals fade in and settle down from the top, or only fade when motion is reduced.
    private var reveal: AnyTransition {
        reduceMotion ? .opacity : .opacity.combined(with: .scale(scale: 0.96, anchor: .top))
    }
}
