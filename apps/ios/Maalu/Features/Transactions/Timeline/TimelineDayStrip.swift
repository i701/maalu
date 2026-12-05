import SwiftUI

/// A row of days as pills; the chosen one is filled and kept in the middle.
struct TimelineDayStrip: View {
    @Binding var selection: Date
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var days = TimelineDay.strip()

    var body: some View {
        ScrollViewReader { proxy in
            ScrollView(.horizontal) {
                LazyHStack(spacing: 8) {
                    ForEach(days) { day in
                        TimelineDayButton(day: day, isSelected: day.id == selectedID) { selection = day.date }
                    }
                }
                .padding(.horizontal, Spacing.screen)
                // room for the chosen pill's glow, which the scroll view would clip
                .padding(.vertical, 12)
            }
            .scrollIndicators(.hidden)
            .scrollClipDisabled()
            .onAppear { proxy.scrollTo(selectedID, anchor: .center) }
            .onChange(of: selectedID) {
                withAnimation(reduceMotion ? nil : .smooth(duration: 0.3)) {
                    proxy.scrollTo(selectedID, anchor: .center)
                }
            }
        }
        .sensoryFeedback(.selection, trigger: selectedID)
    }

    private var selectedID: String { ISODate.string(selection) }
}
