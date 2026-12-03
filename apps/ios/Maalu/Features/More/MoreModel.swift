import Observation

@MainActor @Observable
final class MoreModel {
    /// What waits on the Pending screen: requests from API keys and salaries to split, as the web's badge counts.
    private(set) var pendingCount = 0

    /// Keeps the last count when either call fails.
    func load(using api: Api) async {
        async let approvalCall: ApiResult<CountResponse> = api.get("approvals/count")
        async let taskCall: ApiResult<CountResponse> = api.get("salary-split-tasks/count")
        guard case (.ok(let approvals, _), .ok(let tasks, _)) = await (approvalCall, taskCall), !Task.isCancelled else { return }
        pendingCount = approvals.count + tasks.count
    }
}
