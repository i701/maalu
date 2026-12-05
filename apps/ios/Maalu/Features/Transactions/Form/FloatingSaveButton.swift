import SwiftUI

/// A form's confirm button as a big Liquid Glass button floating at the bottom, with a spinner in its place while the save is on its way. It lives in a `safeAreaBar`, so the form scrolls under it with a soft blurred edge.
struct FloatingSaveButton: View {
    var title: LocalizedStringResource = "Save"
    let isSaving: Bool
    let isEnabled: Bool
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            Group {
                if isSaving {
                    ProgressView().accessibilityLabel("Saving")
                } else {
                    Text(title).font(.app(.body).weight(.semibold))
                }
            }
            .frame(maxWidth: .infinity, minHeight: 46)
            // named here: the label otherwise takes dark ink in light mode, on the blue. Disabled is pale glass, where white would vanish
            .foregroundStyle(isEnabled || isSaving ? Color.white : Color.ink)
        }
        .buttonStyle(.glassProminent)
        // a disabled prominent button keeps its tint, so grey has to be asked for; saving stays blue behind the spinner
        .tint(isEnabled || isSaving ? Color.brand : Color.gray)
        .disabled(!isEnabled || isSaving)
        .padding(.horizontal, 28)
        .padding(.bottom, 10)
    }
}
