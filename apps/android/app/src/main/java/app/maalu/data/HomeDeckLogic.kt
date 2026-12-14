package app.maalu.data

import java.math.BigDecimal
import java.math.RoundingMode
import java.text.DecimalFormat
import java.text.DecimalFormatSymbols
import java.time.LocalDate
import java.time.temporal.ChronoUnit
import java.util.Locale

// The words and figures of Home's deck (the fading parts), kept apart from the drawing so they can be tested.

private val Whole = DecimalFormat("#,##0", DecimalFormatSymbols(Locale.ENGLISH))
private val Exact = DecimalFormat("#,##0.00", DecimalFormatSymbols(Locale.ENGLISH)).apply { roundingMode = RoundingMode.HALF_EVEN }

/**
 * A part's big figure: whole units with separators ("8,240"), and from 100,000 up a short form with one decimal ("143.4K", "2.1M"),
 * so it fits across the stage. Rounded half-even; the exact amount is in the part's sentence.
 */
fun heroNumber(amount: BigDecimal): String {
    val abs = amount.abs()
    val sign = if (amount.signum() < 0) "-" else ""
    val text = when {
        abs >= BigDecimal(1_000_000) -> abs.divide(BigDecimal(1_000_000), 1, RoundingMode.HALF_EVEN).stripTrailingZeros().toPlainString() + "M"
        abs >= BigDecimal(100_000) -> abs.divide(BigDecimal(1_000), 1, RoundingMode.HALF_EVEN).stripTrailingZeros().toPlainString() + "K"
        else -> Whole.format(abs.setScale(0, RoundingMode.HALF_EVEN))
    }
    return sign + text
}

/** A balance as the big figure, to the cent ("-2,712.00"): Accounts shows what an account really holds; the part shrinks it to fit. */
fun heroExact(amount: BigDecimal): String = (if (amount.signum() < 0) "-" else "") + Exact.format(amount.abs())

/** Days from [today] to [end], both counted; at least 1, so a period's last day still divides. */
fun daysLeft(today: LocalDate, end: LocalDate): Long = (ChronoUnit.DAYS.between(today, end) + 1).coerceAtLeast(1)

/** What can be spent each day to last until [end]: [available] shared over the days left, to the cent. */
fun perDay(available: BigDecimal, today: LocalDate, end: LocalDate): BigDecimal =
    available.divide(BigDecimal(daysLeft(today, end)), 2, RoundingMode.HALF_EVEN)

/** When a planned payment falls, in words: overdue, today, in a few days, or its date. */
fun dueWhen(date: LocalDate, today: LocalDate): String {
    val days = ChronoUnit.DAYS.between(today, date)
    return when {
        days < 0 -> "Overdue since ${shortDate(date.toString())}"
        days == 0L -> "Today"
        days == 1L -> "Tomorrow"
        days <= 7 -> "In $days days"
        else -> shortDate(date.toString())
    }
}

/** When something happened, to follow "was": today, yesterday, or on its date. */
fun whenWas(date: LocalDate, today: LocalDate): String = when (ChronoUnit.DAYS.between(date, today)) {
    0L -> "today"
    1L -> "yesterday"
    else -> "on ${shortDate(date.toString())}"
}

/** What a past day (or today) holds under the day wheel: what was spent on it. */
fun spentWords(expense: BigDecimal, currency: String): String =
    if (expense.signum() == 0) "Nothing spent" else "Spent ${formatMoney(expense.toPlainString(), currency)}"

/** What a day to come holds under the day wheel: the [first] planned expense due on it, of [count] in all. */
fun dueWords(first: Transaction?, count: Int): String {
    first ?: return "Nothing due"
    val lead = "${first.title()} due, ${formatMoney(first.amount, first.currency)}"
    return if (count <= 1) lead else "$lead, and ${count - 1} more"
}

/** What a sentence marks with `[brackets]` is: money or a percentage (a figure), a count or a span of time, or a name. */
enum class MarkKind { Money, Percent, Count, Name }

/** A piece of a sentence: plain words ([kind] null) or a mark; [lead] is the one figure the sentence is about. */
data class SentenceRun(val text: String, val kind: MarkKind? = null, val lead: Boolean = false)

/** "MVR 43.86K" and "-MVR 10.15K" are money, "62%" a percentage, "3 months" a count, anything without a digit a name. */
fun markKind(text: String): MarkKind = when {
    Regex("""^[-+−]?[A-Z]{3}\s?[-+−]?\d""").containsMatchIn(text) -> MarkKind.Money
    text.trimEnd().endsWith("%") && text.any(Char::isDigit) -> MarkKind.Percent
    text.any(Char::isDigit) -> MarkKind.Count
    else -> MarkKind.Name
}

/** A sentence cut into runs, in order. The lead is its first figure, money or a percentage: a count ("3 months") never leads. */
fun sentenceRuns(sentence: String): List<SentenceRun> {
    val runs = mutableListOf<SentenceRun>()
    var at = 0
    Regex("""\[([^\]]+)]""").findAll(sentence).forEach { m ->
        if (m.range.first > at) runs += SentenceRun(sentence.substring(at, m.range.first))
        runs += SentenceRun(m.groupValues[1], markKind(m.groupValues[1]))
        at = m.range.last + 1
    }
    if (at < sentence.length) runs += SentenceRun(sentence.substring(at))
    val lead = runs.indexOfFirst { it.kind == MarkKind.Money || it.kind == MarkKind.Percent }
    return runs.mapIndexed { i, r -> if (i == lead) r.copy(lead = true) else r }
}

/**
 * How many rows [row] high, [gap] apart, a part shows in the [room] between its sentence and its figure: as many as fit in [share] of
 * it, so the list uses the room and still breathes, at least one and at most [count].
 */
fun rowsThatFit(room: Float, row: Float, gap: Float, count: Int, share: Float = 0.8f): Int =
    if (count <= 0) 0 else ((room * share + gap) / (row + gap)).toInt().coerceIn(1, count)
