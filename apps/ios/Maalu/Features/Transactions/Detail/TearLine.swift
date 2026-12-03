import SwiftUI

/// The dashed line that parts a receipt.
struct TearLine: View {
    var body: some View {
        DashedLine()
            .stroke(.separator, style: StrokeStyle(lineWidth: 1, dash: [5, 4]))
            .frame(height: 1)
    }
}
