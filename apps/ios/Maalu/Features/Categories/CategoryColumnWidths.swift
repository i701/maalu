import SwiftUI

/// The widths the column header and every row share, growing with the text size.
struct CategoryColumnWidths: DynamicProperty {
    @ScaledMetric(relativeTo: .subheadline) var spent = 68.0
    @ScaledMetric(relativeTo: .subheadline) var bar = 52.0
    @ScaledMetric(relativeTo: .subheadline) var limit = 46.0
}
