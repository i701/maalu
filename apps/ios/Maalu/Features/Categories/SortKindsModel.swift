import Foundation
import Observation

@MainActor @Observable
final class SortKindsModel {
    /// Each category with its own kind (nil follows the parent's, or is not sorted).
    var choices: [SortKindChoice]
    private(set) var isSaving = false
    private(set) var errorMessage: String?
    /// The period's totals; nil when they could not be loaded.
    private let totals: [CategoryTotal]?

    init(categories: [Category], totals: [CategoryTotal]? = nil) {
        choices = categories.map { SortKindChoice(category: $0, kind: $0.kind) }
        self.totals = totals
    }

    var changedCount: Int { choices.filter { $0.kind != $0.category.kind }.count }

    /// Parents with their sub-categories, those with something unsorted when the screen opened first, so nothing moves while sorting.
    var families: [[CategoryTreeRow]] {
        let categories = choices.map(\.category)
        let open = Set(categories.compactMap(\.parentId))
        let families = CategoryFamily.split(CategoryTreeRow.rows(categories, open: open)) { _ in nil }.map(\.rows)
        let isUnsorted = { (family: [CategoryTreeRow]) in family.contains { $0.category.effectiveKind == nil } }
        return families.filter(isUnsorted) + families.filter { !isUnsorted($0) }
    }

    func choice(for id: String) -> SortKindChoice? {
        choices.first { $0.id == id }
    }

    /// What the category would count as once saved: its own kind, else its parent's.
    func effectiveKind(of id: String) -> CategoryKind? {
        guard let choice = choice(for: id) else { return nil }
        return choice.kind ?? choice.category.parentId.flatMap { self.choice(for: $0)?.kind }
    }

    /// Sets the category's own kind; choosing the one it already has clears it.
    func toggle(_ kind: CategoryKind, for id: String) {
        guard let index = choices.firstIndex(where: { $0.id == id }) else { return }
        choices[index].kind = choices[index].kind == kind ? nil : kind
    }

    /// The period's totals as they would read after saving.
    var previewTotals: [CategoryTotal]? {
        totals?.map { total in
            guard choice(for: total.categoryId) != nil else { return total }
            return CategoryTotal(categoryId: total.categoryId, category: total.category, color: total.color, total: total.total, type: total.type, kind: effectiveKind(of: total.categoryId)?.rawValue, parent: total.parent, parentId: total.parentId)
        }
    }

    /// What to change, grouped by the new kind so each group is one bulk request.
    func changes() -> (needs: [String], wants: [String], cleared: [String]) {
        var needs: [String] = []
        var wants: [String] = []
        var cleared: [String] = []
        for choice in choices where choice.kind != choice.category.kind {
            switch choice.kind {
            case .need: needs.append(choice.category.id)
            case .want: wants.append(choice.category.id)
            case nil: cleared.append(choice.category.id)
            }
        }
        return (needs, wants, cleared)
    }

    func save(using api: Api) async -> Bool {
        isSaving = true
        errorMessage = nil
        let changes = changes()
        let requests: [(ids: [String], kind: CategoryKind?)] = [
            (changes.needs, .need),
            (changes.wants, .want),
            (changes.cleared, CategoryKind?.none),
        ]
        for request in requests where !request.ids.isEmpty {
            let result: ApiResult<CategoryKindResult> = await api.patchJSON("categories/kind", body: CategoryKindRequest(ids: request.ids, kind: request.kind))
            if case .failed(_, let message) = result {
                errorMessage = message
                isSaving = false
                return false
            }
        }
        isSaving = false
        return true
    }
}
