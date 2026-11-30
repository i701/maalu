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

/** "November 2026" for a calendar month, else "25 Dec – 24 Jan". */
fun Span.label(): String = periodLabel("$from", "$to")

/** A chart column's full name: "January 2027", with the days when it is not the calendar month. */
fun MonthlyPoint.title(): String {
    val name = monthLabel(LocalDate.parse("$month-01"))
    val span = span() ?: return name
    return if (span.label() == name) name else "$name (${span.label()})"
}

/** Null from a server too old to say which days it counted. */
fun MonthlyPoint.span(): Span? =
    if (dateFrom.isEmpty() || dateTo.isEmpty()) null else Span(LocalDate.parse(dateFrom), LocalDate.parse(dateTo))

/** The last [months] budget periods ending with the one [to] is in, oldest first. */
suspend fun Api.periods(to: LocalDate, months: Int = 1): ApiResult<Monthly> =
    get("stats/monthly", mapOf("months" to "$months", "to" to "$to", "periods" to "true"))

/** The period [to] is in, or null when it cannot be had. */
suspend fun Api.periodOf(to: LocalDate): Span? = (periods(to) as? ApiResult.Ok)?.data?.months?.lastOrNull()?.span()
