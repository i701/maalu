import SwiftUI

extension View {
    /// One warning tap as a destructive question is asked, before anything is gone.
    func warningHaptic(when isAsking: Bool) -> some View {
        sensoryFeedback(.warning, trigger: isAsking) { _, asking in asking }
    }
}
