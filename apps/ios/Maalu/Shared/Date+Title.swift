import Foundation

extension Date {
    /// "Tuesday, 1 December", under the title of a screen that shows things as they stand today.
    var titleDate: String {
        formatted(.dateTime.weekday(.wide).day().month(.wide))
    }
}
