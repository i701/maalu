import SwiftUI

/// Changes asked for with an API key, and salaries waiting for their split, until they are approved.
struct PendingView: View {
    @Environment(Session.self) private var session
    @State private var model = PendingModel()
    @State private var reviewing: SalarySplitTask?
    @State private var message: String?

    var body: some View {
        SurfaceList {
            if let error = model.errorMessage {
                Text(error).foregroundStyle(.red)
            }
            ForEach(model.approvals) { approval in
                PendingApprovalSection(
                    approval: approval,
                    isBusy: model.busyID == approval.id,
                    onApprove: { approve(approval) },
                    onReject: { reject(approval) }
                )
            }
            ForEach(model.tasks) { task in
                PendingTaskSection(
                    task: task,
                    isBusy: model.busyID == task.id,
                    onApprove: { approve(task) },
                    onReview: { reviewing = task },
                    onDismiss: { dismiss(task) }
                )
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
        .alert("Pending", isPresented: Binding(get: { message != nil }, set: { if !$0 { message = nil } })) {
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
