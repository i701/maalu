import Foundation

extension MovePeriod {
    var header: String {
        Span(from: start, to: end)?.label() ?? start
    }
}
