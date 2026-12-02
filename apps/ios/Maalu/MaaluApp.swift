import SwiftUI

@main
struct MaaluApp: App {
    @State private var session = Session()

    init() {
        AppFont.register()
        AppFont.styleNavigationBars()
    }

    var body: some Scene {
        WindowGroup {
            RootView().environment(session).tint(.brand).font(.app(.body)).foregroundStyle(Color.ink)
        }
    }
}
