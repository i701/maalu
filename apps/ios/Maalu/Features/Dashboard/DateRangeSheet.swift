import SwiftUI

/// Two dates for the Dashboard to show instead of a budget period.
struct DateRangeSheet: View {
    @Environment(\.dismiss) private var dismiss
    @State private var start: Date
    @State private var end: Date
    private let onPick: (Span) -> Void

    init(initial: Span, onPick: @escaping (Span) -> Void) {
        _start = State(initialValue: initial.start)
        _end = State(initialValue: initial.end)
        self.onPick = onPick
    }

    private var range: Span { Span(start: start, end: end) }

    var body: some View {
        NavigationStack {
            SurfaceForm {
                Section {
                    DatePicker("From", selection: $start, displayedComponents: .date)
                    DatePicker("To", selection: $end, displayedComponents: .date)
                } footer: {
                    if !range.isUsableRange {
                        Label("Pick an end on or after the start, at most \(Span.maxRangeDays) days in all.", systemImage: "exclamationmark.circle")
                    }
                }
            }
            .navigationTitle("Choose Dates")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Cancel", role: .cancel) { dismiss() }
                }
                ToolbarItem(placement: .confirmationAction) {
                    Button("Show", action: pick)
                        .disabled(!range.isUsableRange)
                }
            }
        }
        .presentationDetents([.medium])
    }

    private func pick() {
        onPick(range)
        dismiss()
    }
}
