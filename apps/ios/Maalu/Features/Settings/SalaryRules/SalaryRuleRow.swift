import SwiftUI

struct SalaryRuleRow: View {
    let rule: SalaryRule
    let currency: String

    var body: some View {
        VStack(alignment: .leading, spacing: 2) {
            HStack {
                Text(rule.targetName).fontWeight(.medium)
                Text(rule.isGoal ? "goal" : "account").font(.app(.caption)).foregroundStyle(.secondary)
            }
            Text(SalaryRuleText.text(rule, currency: currency))
                .font(.app(.subheadline))
                .foregroundStyle(.secondary)
            if rule.auto {
                Label("Moves automatically", systemImage: "bolt").font(.app(.caption)).foregroundStyle(.orange)
            }
        }
    }
}
