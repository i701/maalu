package app.maalu.data

import java.math.BigDecimal
import java.time.LocalDate

// The words of the Budget deck and its opened limits and goals, apart from the drawing so they can be tested. Figures go in `[chips]`.

private fun dec(s: String?): BigDecimal = s?.toBigDecimalOrNull() ?: BigDecimal.ZERO

private fun count(n: Long, one: String, many: String) = "$n ${if (n == 1L) one else many}"

/** The days of the budget's period still to come, today counted; null when the period shown is not the current one. */
fun budgetDaysLeft(b: Budget, today: LocalDate): Long? =
    b.period?.takeIf { it.isCurrent }?.let { daysLeft(today, LocalDate.parse(it.end)) }

/**
 * The Budget's first part: how far over or what is left of the whole budget, how many days there are to go in the current period, and
 * how many limits need a look. With no limits yet it says so.
 */
fun budgetSentence(b: Budget, today: LocalDate): String {
    if (b.lines.isEmpty() && b.fixedLines.isEmpty()) return "You haven't set any limits yet. Add one with +."
    val available = dec(b.totals.available)
    val days = budgetDaysLeft(b, today)
    val togo = days?.let { ", with [${count(it, "day", "days")}] to go." } ?: "."
    // exact, whatever the short-numbers setting: the stack of limits has no big figure, so the sentence carries it
    val head = if (available.signum() < 0) "You're [${formatMoneyFull(available.abs().toPlainString(), b.currency)}] over your budget$togo"
    else "You have [${formatMoneyFull(available.toPlainString(), b.currency)}] left of [${formatMoneyFull(b.totals.amount, b.currency)}]$togo"
    val look = when (b.attention) {
        0 -> ""
        1 -> " [1 limit] needs a look."
        else -> " [${b.attention} limits] need a look."
    }
    return head + look
}

/** The budget's settings in a few words, for the pill over its first part: "Starts on the 28th · warns at 55%". */
fun budgetSettingsShort(b: Budget): String {
    val d = b.periodStartDay
    val suffix = when { d in 11..13 -> "th"; d % 10 == 1 -> "st"; d % 10 == 2 -> "nd"; d % 10 == 3 -> "rd"; else -> "th" }
    return "Starts on the $d$suffix · warns at ${b.warnPercent}%"
}

/** What a limit counts, in a word: its one category's name, or how many. */
private fun counts(categories: List<IdName>): String? = when (categories.size) {
    0 -> null
    1 -> categories[0].name
    else -> "${categories.size} categories"
}

/** The line above a limit: "Monthly limit · a need · Groceries". */
fun limitLine(l: BudgetLine): String = listOfNotNull(
    "Monthly limit", when (l.kind) { "need" -> "a need"; "want" -> "a want"; else -> null }, counts(l.categories),
).joinToString(" · ")

/** The line above a limit for set dates: "For set dates · 1 Nov – 30 Nov". */
fun fixedLine(f: FixedLine): String = listOfNotNull("For set dates", "${shortDate(f.startDate)} – ${shortDate(f.endDate)}", counts(f.categories)).joinToString(" · ")

/**
 * A limit's sentence: how far over it is, or whether it's close or on track with what is left; in the current period, what that comes
 * to a day ([perDayLeft], already worked out) or how many days are still to go when it is already over.
 */
fun limitSentence(name: String, available: String, status: String, currency: String, daysLeft: Long?, perDayLeft: BigDecimal?): String {
    val left = dec(available)
    if (left.signum() < 0) return "[$name] is over its limit by [${formatMoney(left.abs().toPlainString(), currency)}]" +
        (daysLeft?.let { ", with [${count(it, "day", "days")}] to go." } ?: ".")
    val how = if (status == "warning") "is close to its limit" else "is on track"
    return "[$name] $how, with [${formatMoney(left.toPlainString(), currency)}] left." +
        (perDayLeft?.takeIf { it.signum() > 0 }?.let { " That's about [${formatMoney(it.toPlainString(), currency)}] a day." } ?: "")
}

/** A limit's facts: how far over (and what was moved in), or what is left, a day's share of it and how much is used. */
fun limitFacts(available: String, percent: Int, status: String, movedIn: String, currency: String, daysLeft: Long?, perDayLeft: BigDecimal?): List<Fact> {
    val left = dec(available)
    return if (left.signum() < 0) listOfNotNull(
        Fact("Over by", formatMoney(left.abs().toPlainString(), currency), FactTone.Bad),
        dec(movedIn).takeIf { it.signum() != 0 }?.let { Fact("Moved in", formatMoney(it.toPlainString(), currency)) },
        daysLeft?.let { Fact("Days left", "$it") },
    ) else listOfNotNull(
        Fact("Left", formatMoney(left.toPlainString(), currency), if (status == "ok") FactTone.Good else FactTone.Plain),
        perDayLeft?.takeIf { it.signum() > 0 }?.let { Fact("A day", formatMoney(it.toPlainString(), currency)) },
        Fact("Used", "$percent%", if (status == "warning") FactTone.Bad else FactTone.Plain),
    )
}

/** The line above a goal: the account it follows, or the date it is for. */
fun goalLine(g: Goal): String = listOfNotNull(
    "Savings goal",
    g.account?.let { "follows ${it.name}" } ?: g.targetDate?.let { "by ${shortDate(it)} ${LocalDate.parse(it).year}" },
).joinToString(" · ")

/** A goal's sentence: reached, what it needs a month to be full by its date, or how far along it is. */
fun goalSentence(g: Goal): String {
    if (g.reached) return "You've reached your [${g.name}] goal."
    val needed = dec(g.neededPerMonth)
    if (g.targetDate != null && (g.monthsLeft ?: 0) > 0 && needed.signum() > 0)
        return "Your [${g.name}] needs [${formatMoney(needed.toPlainString(), g.currency)}] a month to be full by [${shortDate(g.targetDate)}]."
    return "Your [${g.name}] is [${g.percent}%] of the way, with [${formatMoney(g.remaining, g.currency)}] to go."
}

/** A goal's facts: what is saved, the target and what is still to go. */
fun goalFacts(g: Goal): List<Fact> = listOfNotNull(
    Fact("Saved", formatMoney(g.saved, g.currency)),
    Fact("Target", formatMoney(g.targetAmount, g.currency)),
    if (g.reached) null else Fact("To go", formatMoney(g.remaining, g.currency)),
)

/** The months a goal still has, from this one, named short ("Dec", "Jan"), at most a year of them. */
fun goalMonths(g: Goal, today: LocalDate): List<String> =
    (0 until (g.monthsLeft ?: 0).coerceAtMost(12)).map { today.plusMonths(it.toLong()).month.getDisplayName(java.time.format.TextStyle.SHORT, java.util.Locale.ENGLISH) }

/** A limit's tile caption: "Groceries · over by MVR 2,003.34" or "Getting around · MVR 145.00 left". */
fun limitCaption(name: String, available: String, currency: String): String {
    val left = dec(available)
    return if (left.signum() < 0) "$name · over by ${formatMoney(left.abs().toPlainString(), currency)}" else "$name · ${formatMoney(left.toPlainString(), currency)} left"
}

/** A goal's tile caption: reached, the date it is for, or what is still to go. */
fun goalCaption(g: Goal): String = when {
    g.reached -> "${g.name} · reached"
    g.targetDate != null -> "${g.name} · by ${shortDate(g.targetDate)}"
    else -> "${g.name} · ${formatMoney(g.remaining, g.currency)} to go"
}

/**
 * How much of a limit's tile is solid: what was spent of what it allows, or, past the limit, where the limit ends along what was
 * spent (the rest is the overrun); [over] says which.
 */
data class TileShare(val solid: Float, val over: Boolean)

fun limitTileShare(spent: BigDecimal, allowed: BigDecimal): TileShare {
    val s = spent.max(BigDecimal.ZERO)
    val a = allowed.max(BigDecimal.ZERO)
    return when {
        s > a && s.signum() > 0 -> TileShare(a.divide(s, 4, java.math.RoundingMode.HALF_EVEN).toFloat(), over = true)
        a.signum() == 0 -> TileShare(0f, over = false)
        else -> TileShare(s.divide(a, 4, java.math.RoundingMode.HALF_EVEN).toFloat(), over = false)
    }
}

/**
 * The goals' part: what they hold together of what they aim for, then the goal with the nearest date that still needs money each
 * month. One goal says it alone.
 */
fun goalsSentence(goals: List<Goal>): String {
    if (goals.size == 1) return goalSentence(goals[0])
    val currency = goals.first().currency
    val mine = goals.filter { it.currency == currency }
    val saved = mine.fold(BigDecimal.ZERO) { sum, g -> sum + dec(g.saved) }
    val target = mine.fold(BigDecimal.ZERO) { sum, g -> sum + dec(g.targetAmount) }
    val next = goals.filter { !it.reached && it.targetDate != null && (it.monthsLeft ?: 0) > 0 && dec(it.neededPerMonth).signum() > 0 }.minByOrNull { it.targetDate ?: "" }
    return "Your goals hold [${formatMoney(saved.toPlainString(), currency)}] of [${formatMoney(target.toPlainString(), currency)}]." +
        (next?.let { g -> " [${g.name}] needs [${formatMoney(dec(g.neededPerMonth).toPlainString(), g.currency)}] a month to be full by [${shortDate(g.targetDate ?: "")}]." } ?: "")
}
