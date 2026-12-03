import SwiftUI

struct PlanView: View {
    @Environment(Session.self) private var session
    @State private var model = PlanModel()
    @State private var dialog = MarkPaidDialogModel()

    var body: some View {
        SurfaceList {
            if let available = model.available, let plan = model.plan {
                PlanSummarySection(available: available, overdueCount: model.overdueCount, firstShort: plan.firstShort)
                if plan.days.isEmpty {
                    Section { Text("Nothing is planned for the rest of the period.").foregroundStyle(.secondary) }
                }
                ForEach(plan.days) { day in
                    PlanDaySection(day: day, today: available.today, currency: available.currency, onMarkPaid: markPaid)
                }
                PlanSidebarSections(available: available)
            }
        }
        .overlay { PlanPlaceholder(model: model, retry: reloadNow) }
        .gradientHeader(.accentAmber)
        .navigationTitle("Month plan")
        .navigationBarTitleDisplayMode(.inline)
        .datedTitle(model.available.flatMap { Span(from: $0.periodStart, to: $0.periodEnd)?.label() } ?? "")
        .markPaidDialog(dialog, session: session)
        .refreshable { await load() }
        .task { await load() }
    }

    private func load() async {
        guard let api = session.api else { return }
        await model.load(using: api)
    }

    private func markPaid(_ row: PlanRow) {
        Task {
            guard let api = session.api else { return }
            await dialog.present(transactionID: row.id, named: row.title, using: api, onDone: reloadNow)
        }
    }

    private func reloadNow() {
        Task { await load() }
    }
}
