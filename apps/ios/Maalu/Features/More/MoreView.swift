import SwiftUI

struct MoreView: View {
    @Environment(Session.self) private var session
    @State private var model = MoreModel()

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
                                    NavigationLink(value: item) {
                                        MoreTile(item: item, count: item.id == "pending" ? model.pendingCount : 0)
                                    }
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
            // runs again each time this comes back into view, so a request just answered drops off
            .task { await loadCount() }
            .gradientHeader(.brand)
            .navigationTitle("More")
            .navigationDestination(for: MoreItem.self) { item in
                MoreDestinationView(item: item)
            }
        }
    }

    private func loadCount() async {
        guard let api = session.api else { return }
        await model.load(using: api)
    }

    private func signOut() {
        Task { await session.signOut() }
    }
}
