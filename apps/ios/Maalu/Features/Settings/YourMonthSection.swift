import SwiftUI

struct YourMonthSection: View {
    let startDay: Int
    let onChange: () -> Void

    var body: some View {
        Section {
            LabeledContent("Periods start on", value: startDay == 1 ? String(localized: "the 1st") : String(localized: "day \(startDay)"))
            Button("Change", action: onChange)
        } header: {
            Text("Your month")
        } footer: {
            Text("The budget and the reports follow this.")
        }
    }
}
