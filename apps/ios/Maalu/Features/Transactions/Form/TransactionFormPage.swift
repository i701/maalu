import SwiftUI

/// The form for one transaction type: its own Form, laid out for that type whatever the draft's type is right now, so the neighbouring page can be seen while swiping.
struct TransactionFormPage: View {
    @Bindable var model: TransactionFormModel
    let type: TransactionType
    /// The home indicator's height, added to the room left under the last row for the Save button.
    let bottomInset: CGFloat
    let onSaveAndAddAnother: () -> Void
    @FocusState private var isAmountFocused: Bool
    /// Whether anything has scrolled up under the container's top edge: only then is it softened, so at rest the amount band is clean.
    @State private var isScrolled = false

    var body: some View {
        // the amount and the account rows set their own row look (edge to edge, bare slabs), which `SurfaceSections` would drop, so only what follows goes through it
        SurfaceForm(keepsSections: true) {
            if type != .transfer {
                TransactionTypeSection(model: model, isAmountFocused: $isAmountFocused)
            }
            TransactionAccountSection(model: model)
            SurfaceSections {
                if type != .transfer {
                    TransactionDetailsSection(model: model)
                    TransactionItemsSection(model: model)
                }
                TransactionDateSection(model: model)
                TransactionLocationSection(location: $model.draft.location)
                if model.isNewEntry {
                    TransactionAttachmentsSection(model: model)
                }
                if let message = model.errorMessage {
                    Text(message).foregroundStyle(.red)
                }
                if model.isNewEntry {
                    Section {
                        Button("Save and Add Another", action: onSaveAndAddAnother).disabled(!model.canSave)
                    } footer: {
                        if model.savedCount > 0 {
                            Text("Saved \(model.savedCount). Enter the next one.")
                        }
                    }
                }
            }
        }
        .scrollDismissesKeyboard(.automatic)
        // the amount's band starts flush with the container's top; room above the slabs, and below everything where the Save button sits over the form
        .contentMargins(.top, type == .transfer ? 16 : 0, for: .scrollContent)
        .contentMargins(.bottom, 84 + bottomInset, for: .scrollContent)
        .onScrollGeometryChange(for: Bool.self) { $0.contentOffset.y + $0.contentInsets.top > 4 } action: { isScrolled = $1 }
        .overlay(alignment: .top) {
            EdgeBlur(edge: .top, height: 36)
                .opacity(isScrolled ? 1 : 0)
                .animation(.easeOut(duration: 0.2), value: isScrolled)
        }
        .environment(\.formType, type)
    }
}
