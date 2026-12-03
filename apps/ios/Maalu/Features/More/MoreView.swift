import SwiftUI

struct MoreView: View {
    @Environment(Session.self) private var session

    private let columns = [GridItem(.flexible(), spacing: 8), GridItem(.flexible(), spacing: 8)]

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 16) {
                    ForEach(MoreDestinations.groups) { group in
                        VStack(alignment: .leading, spacing: 8) {
                            Text(group.title)
                                .font(.app(.subheadline))
                                .foregroundStyle(Color.inkSecondary)
                                .padding(.horizontal, 4)
                            LazyVGrid(columns: columns, spacing: 8) {
                                ForEach(group.items) { item in
                                    NavigationLink(value: item) { MoreTile(item: item) }
                                        .buttonStyle(.pressable)
                                }
                            }
                        }
                    }
                    MoreAccountCard(server: session.server ?? "", onSignOut: signOut)
                }
                .padding(.horizontal, 16)
                .padding(.bottom, 24)
            }
            .gradientHeader(.brand)
            .navigationTitle("More")
            .navigationDestination(for: MoreItem.self) { item in
                MoreDestinationView(item: item)
            }
        }
    }

    private func signOut() {
        Task { await session.signOut() }
    }
}
