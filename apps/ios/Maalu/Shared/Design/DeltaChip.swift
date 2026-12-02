import SwiftUI

/// How something moved: an arrow and a few words on a pale wash of green (good), red (bad) or grey.
struct DeltaChip: View {
    let text: String
    let systemImage: String
    let tone: DeltaTone
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        let ink = tone.ink(in: scheme)
        HStack(spacing: 5) {
            Image(systemName: systemImage)
            Text(text)
        }
            .font(.app(.footnote).weight(.semibold))
            .lineLimit(1)
            .fixedSize()
            .foregroundStyle(ink)
            .padding(.horizontal, 10)
            .padding(.vertical, 5)
            .background(ink.opacity(scheme == .dark ? 0.2 : 0.13), in: .capsule)
    }
}
