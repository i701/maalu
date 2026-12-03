import MapKit
import SwiftUI

/// Where spending went: expenses marked with a location, grouped by spot, on Apple's map.
struct PlacesView: View {
    @Environment(Session.self) private var session
    @State private var model = PlacesModel()
    @State private var position = MapCameraPosition.automatic
    @State private var isFullScreen = false

    var body: some View {
        @Bindable var model = model
        SurfaceList {
            Section {
                Picker("Range", selection: $model.range) {
                    ForEach(PlaceRange.allCases) { range in
                        Text(range.title).tag(range)
                    }
                }
                .pickerStyle(.segmented)
            }
            if let message = model.errorMessage {
                Text(message).foregroundStyle(.red)
            }
            if !model.visible.isEmpty {
                Section {
                    PlacesMap(model: model, position: $position, isFullScreen: $isFullScreen, onSelect: select)
                        .frame(height: 320)
                } footer: {
                    Text("Each circle is a spot, sized by what was spent there. Tap one, or a spot below, to find it.")
                }
                .containerValue(\.sectionRowInsets, EdgeInsets())
                Section("Spots") {
                    ForEach(model.visible) { place in
                        Button { select(place) } label: {
                            PlaceRow(place: place, currency: model.currency, isSelected: place.id == model.selectedID)
                                .contentShape(Rectangle())
                        }
                        .buttonStyle(.pressableRow)
                    }
                }
            }
        }
        .overlay { PlacesPlaceholder(model: model) }
        .fullScreenCover(isPresented: $isFullScreen) {
            PlacesMap(model: model, position: $position, isFullScreen: $isFullScreen, onSelect: select)
                .ignoresSafeArea(edges: .bottom)
        }
        .navigationTitle("Places")
        .navigationBarTitleDisplayMode(.inline)
        .searchable(text: $model.search, prompt: "Search places")
        .onChange(of: model.search, searchChanged)
        .refreshable { await load() }
        .task(id: model.range) { await load() }
    }

    private func load() async {
        guard let api = session.api else { return }
        await model.load(using: api)
        position = .automatic
    }

    /// A pick points into the narrowed list, so a new search drops it and fits the map again.
    private func searchChanged() {
        model.selectedID = nil
        position = .automatic
    }

    private func select(_ place: PlaceTotal) {
        model.selectedID = place.id
        withAnimation {
            position = .region(MKCoordinateRegion(center: place.coordinate, latitudinalMeters: 600, longitudinalMeters: 600))
        }
    }
}
