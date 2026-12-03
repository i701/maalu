import Foundation
import Observation

@MainActor @Observable
final class PendingModel {
    private(set) var tasks: [SalarySplitTask] = []
    private(set) var approvals: [Approval] = []
    private(set) var isLoading = true
    private(set) var errorMessage: String?
    /// The task or approval being answered; every action waits until it is done.
    private(set) var busyID: String?
    /// Loads overlap (a pull to refresh and the reload after a decision): each is numbered as it
    /// starts, and an answer older than the one shown is dropped, so a decided card can't return.
    @ObservationIgnored private var loadsStarted = 0
    @ObservationIgnored private var loadShown = 0

    func load(using api: Api) async {
        loadsStarted += 1
        let mine = loadsStarted
        async let taskCall: ApiResult<[SalarySplitTask]> = api.get("salary-split-tasks")
        async let approvalCall: ApiResult<[Approval]> = api.get("approvals")
        let (taskResult, approvalResult) = await (taskCall, approvalCall)
        guard !Task.isCancelled, mine > loadShown else { return }
        loadShown = mine
        isLoading = false
        if case .ok(let loadedTasks, _) = taskResult { tasks = loadedTasks }
        if case .ok(let loadedApprovals, _) = approvalResult { approvals = loadedApprovals }
        switch (taskResult, approvalResult) {
        case (.failed(_, let message), _), (_, .failed(_, let message)):
            errorMessage = message
        default:
            errorMessage = nil
        }
    }

    var isEmpty: Bool { tasks.isEmpty && approvals.isEmpty }

    /// Makes the change, as the person signed in. One that no longer works keeps waiting. Returns a message to show.
    func approve(_ approval: Approval, using api: Api) async -> String {
        busyID = approval.id
        defer { busyID = nil }
        let result = await api.post("approvals/\(approval.id)/approve")
        if case .ok = result { decided(approval.id) }
        await load(using: api)
        if case .failed(_, let message) = result { return message }
        return String(localized: "Approved: \(approval.title)")
    }

    /// Drops it; nothing changes. Returns a message to show.
    func reject(_ approval: Approval, using api: Api) async -> String {
        busyID = approval.id
        defer { busyID = nil }
        let result = await api.post("approvals/\(approval.id)/reject")
        if case .ok = result { decided(approval.id) }
        await load(using: api)
        if case .failed(_, let message) = result { return message }
        return String(localized: "Rejected. Nothing changed.")
    }

    /// Makes every line that can be made, as proposed. Returns a message to show.
    func approve(_ task: SalarySplitTask, using api: Api) async -> String {
        busyID = task.id
        defer { busyID = nil }
        let lines = SalarySplitLine.lines(of: task.plan)
        let result: ApiResult<SalarySplitResult> = await api.postJSON("transactions/\(task.plan.salaryId)/salary-split", body: SalarySplitRequest(lines: lines))
        if case .ok = result { decided(task.id) }
        await load(using: api)
        switch result {
        case .ok(let value, _):
            return value.message
        case .failed(_, let message):
            return message
        }
    }

    /// The salary can still be split by hand later. Returns a message to show.
    func dismiss(_ task: SalarySplitTask, using api: Api) async -> String {
        busyID = task.id
        defer { busyID = nil }
        let result = await api.post("salary-split-tasks/\(task.id)/dismiss")
        if case .ok = result { decided(task.id) }
        await load(using: api)
        if case .failed(_, let message) = result { return message }
        return String(localized: "Dismissed. You can still split it from the salary.")
    }

    /// A decision went through: its row goes now, even if the reload after it fails, and no load
    /// started before it can bring it back.
    private func decided(_ id: String) {
        approvals.removeAll { $0.id == id }
        tasks.removeAll { $0.id == id }
        loadShown = loadsStarted
    }
}
