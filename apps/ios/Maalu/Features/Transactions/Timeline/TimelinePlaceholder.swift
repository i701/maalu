import SwiftUI

/// What stands in for the timeline while the chosen day loads, could not load, or has nothing.
struct TimelinePlaceholder: View {
    let model: TransactionsModel
    let retry: () -> Void
    let clearFilters: () -> Void

    var body: some View {
        if model.hasLoadedShownDay {
            if model.filter.isActive {
                ContentUnavailableView {
                    Label("No matching transactions", systemImage: "line.3.horizontal.decrease")
                } actions: {
                    Button("Clear filters", action: clearFilters)
                }
            } else {
                ContentUnavailableView("Nothing on this day", systemImage: "calendar")
            }
        } else if let message = model.errorMessage, !model.isLoading {
            ContentUnavailableView {
                Label("Could not load transactions", systemImage: "exclamationmark.triangle")
            } description: {
                Text(message)
            } actions: {
                Button("Try again", action: retry)
            }
        } else {
            ProgressView()
        }
    }
}
