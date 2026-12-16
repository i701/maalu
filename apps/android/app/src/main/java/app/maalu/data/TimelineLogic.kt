package app.maalu.data

import java.time.LocalDate

// The Transactions timeline (iOS's TimelineHour and TimelineDay): one day at a time, its transactions down an hour ruler.

/** One hour on the day's ruler and what happened in it, the latest first. */
data class TimelineHour(val hour: Int, val items: List<Transaction>)

/** The hour of a transaction's time ("14:05:00" is 14), or null when it has none. */
fun hourOf(time: String?): Int? = time?.take(2)?.toIntOrNull()?.takeIf { it in 0..23 }

/**
 * Night at the top, morning at the bottom: every hour from one after the latest timed transaction down to one before the earliest,
 * empty ones included, each with its transactions latest first (ties keep the API's order). Those with no time are left out; they go
 * under "Any time".
 */
fun timelineHours(transactions: List<Transaction>): List<TimelineHour> {
    val byHour = transactions.mapNotNull { t -> hourOf(t.time)?.let { it to t } }
        .groupBy({ it.first }, { it.second })
        .mapValues { (_, list) -> list.sortedByDescending { it.time } }
    val first = byHour.keys.minOrNull() ?: return emptyList()
    val last = byHour.keys.max()
    return ((last + 1).coerceAtMost(23) downTo (first - 1).coerceAtLeast(0)).map { TimelineHour(it, byHour[it].orEmpty()) }
}

/** The days on the strip: a year back and two months ahead, for what is planned. */
fun timelineDays(today: LocalDate): List<LocalDate> = (-365L..60L).map { today.plusDays(it) }

/**
 * The timeline's line about its day, under the day's name, figures in `[chips]`: what was spent and what came in, or that the day is
 * still to come.
 */
fun timelineSentence(isToday: Boolean, future: Boolean, spent: java.math.BigDecimal, income: java.math.BigDecimal, currency: String): String {
    if (future) return "Still to come."
    fun money(v: java.math.BigDecimal) = formatMoney(v.toPlainString(), currency)
    val out = when {
        spent.signum() == 0 -> if (isToday) "Nothing spent so far." else "Nothing spent."
        isToday -> "You've spent [${money(spent)}] so far."
        else -> "You spent [${money(spent)}]."
    }
    // what came in is a sentence of its own, on its own line
    return out + if (income.signum() > 0) "\n[${money(income)}] came in." else ""
}

/** A line of the ruler: an hour (with transactions, or a lone empty one), or a stretch of empty hours folded into one break. */
sealed interface RulerLine {
    data class Hour(val hour: TimelineHour) : RulerLine

    /** Empty hours from [latest] down to [earliest]; [label] is the stretch they cover, earliest first ("8 AM–10 PM"). */
    data class Quiet(val latest: Int, val earliest: Int) : RulerLine {
        val label: String get() = "${hourLabel(earliest)}–${hourLabel(latest + 1)}"
    }
}

/** Folds every run of two or more empty hours into one [RulerLine.Quiet], so a day busy at both ends does not scroll through the hours between. */
fun foldQuiet(hours: List<TimelineHour>): List<RulerLine> {
    val out = mutableListOf<RulerLine>()
    var i = 0
    while (i < hours.size) {
        var j = i
        if (hours[i].items.isEmpty()) while (j + 1 < hours.size && hours[j + 1].items.isEmpty()) j++
        out += if (j > i) RulerLine.Quiet(hours[i].hour, hours[j].hour) else RulerLine.Hour(hours[i])
        i = j + 1
    }
    return out
}

/** An hour on the ruler, on the twelve-hour clock: "12 AM", "7 AM", "12 PM", "3 PM" (24 is the midnight that ends the day). */
fun hourLabel(hour: Int): String {
    val h = hour % 24
    return "${if (h % 12 == 0) 12 else h % 12} ${if (h < 12) "AM" else "PM"}"
}

/** A transaction's time for its badge on the ruler, as the clock reading and its half of the day ("07:41:00" is "7:41" and "AM"). */
fun clockLabel(time: String?): Pair<String, String>? {
    val h = hourOf(time) ?: return null
    val m = time?.drop(3)?.take(2)?.takeIf { it.length == 2 && it.all(Char::isDigit) } ?: "00"
    return "${if (h % 12 == 0) 12 else h % 12}:$m" to if (h < 12) "AM" else "PM"
}
