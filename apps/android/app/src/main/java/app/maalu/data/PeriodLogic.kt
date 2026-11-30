package app.maalu.data

import java.time.LocalDate
import java.time.temporal.ChronoUnit

// Ported from apps/web/src/lib/period.ts. The API knows where the budget periods fall (`stats/monthly` with `periods`),
// so nothing here works that out; with start day 1 they are calendar months.

/** A stretch of days, both ends counted. */
data class Span(val from: LocalDate, val to: LocalDate)

/** The longest custom range: what the net worth line can draw. */
const val MAX_RANGE_DAYS = 400L

fun Span.isUsableRange(): Boolean = ChronoUnit.DAYS.between(from, to) in 0 until MAX_RANGE_DAYS

/** The same number of days, ending the day before this one starts. */
fun Span.before(): Span = Span(from.minusDays(ChronoUnit.DAYS.between(from, to) + 1), from.minusDays(1))

/** "November 2026" for a calendar month, else "25 Dec – 24 Jan"; years are shown only when asked for. */
fun Span.label(withYear: Boolean = false): String {
    val plain = periodLabel("$from", "$to")
    if (!withYear || (from.dayOfMonth == 1 && to == from.plusMonths(1).minusDays(1))) return plain
    return "${shortDate("$from")} ${from.year} – ${shortDate("$to")} ${to.year}"
}

/** What the dates shown are held against, in words short enough for a pill. */
fun comparedWith(shown: Span, custom: Boolean): String {
    if (!custom) return if (shown.from.dayOfMonth == 1) "last month" else "last period"
    val days = ChronoUnit.DAYS.between(shown.from, shown.to) + 1
    return if (days == 1L) "the day before" else "the $days days before"
}

/** A chart column's full name: "January 2027", with the days when it is not the calendar month. */
fun MonthlyPoint.title(): String {
    val name = monthLabel(LocalDate.parse("$month-01"))
    val span = span()
    return if (span.label() == name) name else "$name (${span.label()})"
}

/** The days counted. A server too old to say counts calendar months, so that is what its month means. */
fun MonthlyPoint.span(): Span {
    if (dateFrom.isNotEmpty() && dateTo.isNotEmpty()) return Span(LocalDate.parse(dateFrom), LocalDate.parse(dateTo))
    return monthBounds(LocalDate.parse("$month-01")).let { Span(it.first, it.second) }
}

/** The last [months] budget periods ending with the one [to] is in, oldest first. */
suspend fun Api.periods(to: LocalDate, months: Int = 1): ApiResult<Monthly> =
    get("stats/monthly", mapOf("months" to "$months", "to" to "$to", "periods" to "true"))

/** The period [to] is in, or null when it cannot be had. */
suspend fun Api.periodOf(to: LocalDate): Span? = (periods(to) as? ApiResult.Ok)?.data?.months?.lastOrNull()?.span()
