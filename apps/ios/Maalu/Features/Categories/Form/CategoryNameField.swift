import SwiftUI

/// The name, large, under a dot of the chosen colour; with no colour chosen it says so.
struct CategoryNameField: View {
    @Binding var name: String
    @Binding var color: String?
    let isNameLocked: Bool
    let allowsAutomatic: Bool
    @ScaledMetric private var dot = 14.0

    var body: some View {
        VStack(spacing: 6) {
            Circle()
                .fill(Color(accent: color))
                .frame(width: dot, height: dot)
                .accessibilityHidden(true)
            TextField("Name", text: $name)
                .font(.app(.title2))
                .bold()
                .multilineTextAlignment(.center)
                .submitLabel(.done)
                .disabled(isNameLocked)
            if allowsAutomatic {
                if color == nil {
                    Text("Automatic colour")
                        .font(.app(.caption))
                        .foregroundStyle(.secondary)
                } else {
                    Button("Use Automatic", action: useAutomatic)
                        .font(.app(.caption))
                }
            }
        }
    }

    private func useAutomatic() {
        color = nil
    }
}
