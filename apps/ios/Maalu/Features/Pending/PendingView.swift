import SwiftUI

/// Changes asked for with an API key, and salaries waiting for their split, until they are approved.
struct PendingView: View {
    @Environment(Session.self) private var session
    @State private var model = PendingModel()
    @State private var reviewing: SalarySplitTask?
    @State private var message: String?
    @State private var editing: Approval?

    var body: some View {
        // the requests set their own row look, which `SurfaceSections` would drop, so only the salaries go through it
        SurfaceList(keepsSections: true) {
            SurfaceSections {
                if let error = model.errorMessage {
                    Text(error).foregroundStyle(.red)
                }
            }
            if !model.approvals.isEmpty {
                PendingApprovalSection(
                    approvals: model.approvals,
                    isBusy: model.busyID != nil,
                    onApprove: approve,
                    onReject: reject,
                    onEdit: { editing = $0 }
                )
            }
            SurfaceSections {
                ForEach(model.tasks) { task in
                    PendingTaskSection(
                        task: task,
                        isBusy: model.busyID != nil,
                        onApprove: { approve(task) },
                        onReview: { reviewing = task },
                        onDismiss: { dismiss(task) }
                    )
                }
            }
        }
        .overlay {
            if model.isLoading {
                ProgressView()
            } else if model.isEmpty && model.errorMessage == nil {
                ContentUnavailableView("Nothing is waiting", systemImage: "checkmark.circle", description: Text("What an API key (an AI agent, a script) asks to change, and the split of a salary when you have split rules, wait here for you to approve."))
            }
        }
        .gradientHeader(.accentOrange)
        .navigationTitle("Pending")
        .navigationBarTitleDisplayMode(.inline)
        .refreshable { await load() }
        .task { await load() }
        .sheet(item: $reviewing) { task in
            SalarySplitView(transactionID: task.plan.salaryId) {
                Task { await load() }
            }
        }
        .sheet(item: $editing) { approval in
            TransactionFormView(revising: approval) {
                Task { await load() }
            }
        }
        .alert("Pending",isPresented: Binding(get: { message != nil }, set: { if !$0 { message = nil } })) {
        } message: {
            Text(message ?? "")
        }
    }

    private func approve(_ task: SalarySplitTask) {
        Task {
            guard let api = session.api else { return }
            message = await model.approve(task, using: api)
        }
    }

    private func approve(_ approval: Approval) {
        Task {
            guard let api = session.api else { return }
            message = await model.approve(approval, using: api)
        }
    }

    private func reject(_ approval: Approval) {
        Task {
            guard let api = session.api else { return }
            message = await model.reject(approval, using: api)
        }
    }

    private func dismiss(_ task: SalarySplitTask) {
        Task {
            guard let api = session.api else { return }
            message = await model.dismiss(task, using: api)
        }
    }

    private func load() async {
        guard let api = session.api else { return }
        await model.load(using: api)
    }
}
