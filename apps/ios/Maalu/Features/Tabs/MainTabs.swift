import SwiftUI

struct MainTabs: View {
    @State private var selection = MainTab.dashboard

    var body: some View {
        // the tab bar takes the selected screen's accent; each screen goes back to the brand's blue so the colour stays in the bar
        // icons only: the label is still the accessibility name
        TabView(selection: $selection) {
            Tab(value: MainTab.dashboard) {
                DashboardView().tint(.brand)
            } label: {
                Label("Dashboard", image: selection == .dashboard ? "TabDashboardSelected" : "TabDashboard").labelStyle(.iconOnly)
            }
            Tab(value: MainTab.transactions) {
                TransactionsView().tint(.brand)
            } label: {
                Label("Transactions", image: selection == .transactions ? "TabTransactionsSelected" : "TabTransactions").labelStyle(.iconOnly)
            }
            Tab(value: MainTab.accounts) {
                AccountsView().tint(.brand)
            } label: {
                Label("Accounts", image: selection == .accounts ? "TabAccountsSelected" : "TabAccounts").labelStyle(.iconOnly)
            }
            Tab(value: MainTab.budget) {
                BudgetView().tint(.brand)
            } label: {
                Label("Budget", image: selection == .budget ? "TabBudgetSelected" : "TabBudget").labelStyle(.iconOnly)
            }
            Tab(value: MainTab.more) {
                MoreView().tint(.brand)
            } label: {
                Label("More", image: selection == .more ? "TabMoreSelected" : "TabMore").labelStyle(.iconOnly)
            }
        }
        .tabBarMinimizeBehavior(.onScrollDown)
        .accentTint(selection.accent)
    }
}
