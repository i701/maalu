package app.maalu.data

import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import java.math.BigDecimal

// Ported from apps/web/src/lib/banks.ts and the API's bank ledger: keep them in step.

/** The brand of a bank by the name typed on the account (any case, spaces around ignored), or null for any other bank. */
enum class BankBrand { Mib, Bml }

fun bankBrand(bank: String): BankBrand? = BankBrand.entries.firstOrNull { it.name.equals(bank.trim(), ignoreCase = true) }

/** The Dashboard's title: a greeting once the person has a name. */
fun dashboardTitle(name: String?): String = if (name.isNullOrBlank()) "Dashboard" else "Hi, $name"

/** Whether an account's transactions on [day] (ISO) come from its linked bank: from its link day, or always when linked from the start. */
fun bankHolds(a: Account, day: String): Boolean =
    !a.linkedBank.isNullOrBlank() && (a.linkedSince.isNullOrBlank() || day >= a.linkedSince)

/** Why an account can't take a transaction added by hand on [day], or null when it can. */
fun bankBlocks(a: Account, day: String, planned: Boolean): String? {
    if (planned || !bankHolds(a, day)) return null
    return "From ${(a.linkedBank ?: "the bank").uppercase()}: switch on Planned to add it"
}

/** The account a new transaction starts in: the default one, unless a linked account's bank holds it on [day]. */
fun usableDefault(accounts: List<Account>, defaultId: String?, day: String): Account? =
    accounts.firstOrNull { it.id == defaultId && !bankHolds(it, day) }

/** What a transaction form locks on a row from a linked account's bank: [fields] (amount, account, day, Planned) and [time] when the bank gave it. */
data class BankLock(val fields: Boolean = false, val time: Boolean = false)

fun bankLock(t: Transaction?): BankLock {
    val fields = t?.bankHeld == true
    return BankLock(fields = fields, time = fields && t?.bankTime == true)
}

/** A bank row's fields (what the bank sent) as name and text, in the bank's order, leaving the empty ones out. */
fun bankRowFields(raw: JsonObject): List<Pair<String, String>> = raw.entries.mapNotNull { (name, value) ->
    val text = when {
        value is JsonPrimitive && value.content.isEmpty() -> ""
        value is JsonPrimitive && value.isString -> value.content
        else -> value.toString()
    }
    if (text.isEmpty() || text == "null") null else name to text
}

private fun rowCount(n: Int) = "$n ${if (n == 1) "row" else "rows"}"

/**
 * How an account's balance stands against its bank's, and what of the bank's rows explains a difference:
 * "Matches BML · 1 not settled by BML yet" or "MVR 520.00 less than BML: 2 rows waiting (MVR 520.00)".
 */
fun bankGapText(s: BankLedgerSummary, currency: String): String {
    val bank = s.bank.uppercase()
    val reasons = buildList {
        if (s.waiting > 0) add("${rowCount(s.waiting)} waiting (${formatMoney(s.waitingAmount, currency)})")
        if (s.leftOut > 0) add("${s.leftOut} left out")
        if (s.notSettled > 0) add("${s.notSettled} not settled by $bank yet")
        if ((s.held.toBigDecimalOrNull() ?: BigDecimal.ZERO).signum() > 0) add("${formatMoney(s.held, currency)} held")
    }
    val why = if (reasons.isEmpty()) "" else ": ${reasons.joinToString(", ")}"
    val diff = s.difference?.toBigDecimalOrNull() ?: return "${bank} gave no balance$why"
    if (diff.signum() == 0) return listOf("Matches $bank") .plus(reasons).joinToString(" · ")
    val size = formatMoney(diff.abs().toPlainString(), currency)
    return "$size ${if (diff.signum() > 0) "less" else "more"} than $bank$why"
}

/** What a read of a bank left, in a sentence: linked accounts up to date, rows waiting for review, accounts not in Maalu yet. */
fun readSummary(bank: String, accounts: List<BankAccountLink>): String {
    val read = accounts.filter { it.canFetch }
    val linked = read.filter { it.linked && it.waiting == 0 }.map { it.accountName ?: "an account" }
    val review = read.filter { it.accountName != null && (!it.linked || it.waiting > 0) }
    val unknown = read.filter { it.accountName == null && it.waiting > 0 }
    val parts = mutableListOf<String>()
    if (linked.isNotEmpty()) parts += "${linked.joinToString(", ")} ${if (linked.size == 1) "is" else "are"} up to date"
    val waiting = review.sumOf { it.waiting }
    if (waiting > 0) parts += "${rowCount(waiting)} ${if (waiting == 1) "waits" else "wait"} for review on the web's Import page"
    val elsewhere = unknown.sumOf { it.waiting }
    if (elsewhere > 0) {
        val where = if (unknown.size == 1) "a bank account" else "${unknown.size} bank accounts"
        parts += "${rowCount(elsewhere)} ${if (elsewhere == 1) "is" else "are"} in $where not in Maalu yet"
    }
    return "Read ${bank.uppercase()}: ${parts.joinToString(". ").ifEmpty { "nothing new" }}."
}

private fun digitsOf(number: String?): String = number.orEmpty().filter(Char::isLetterOrDigit)

/** The connection that reaches [a] (linked, or by its account number), or null. */
fun connectionForAccount(connections: List<BankConnection>, a: Account): BankConnection? =
    connections.firstOrNull { c -> c.accounts.any { link -> link.linked && link.accountId == a.id } }
        ?: connections.firstOrNull { c ->
            val mine = digitsOf(a.accountNumber)
            mine.isNotEmpty() && c.accounts.any { link -> !link.linked && digitsOf(link.number) == mine }
        }

/** The bank account link that belongs to [a] in [c] (linked to it, or matching its number), or null. */
fun bankAccountFor(c: BankConnection, a: Account): BankAccountLink? =
    c.accounts.firstOrNull { link -> link.linked && link.accountId == a.id }
        ?: c.accounts.firstOrNull { link -> !link.linked && digitsOf(link.number) == digitsOf(a.accountNumber) }

/** What became of a bank row in Maalu: its label. */
fun bankRowStatusLabel(status: String): String = when (status) {
    "matched" -> "In Maalu"
    "ignored" -> "Left out"
    else -> "Waiting"
}

/** "10 Nov, 14:32" for a bank row: the day it happened and its time when the bank gave one. */
fun bankRowWhen(r: BankLedgerRow): String {
    val day = runCatching { shortDate(r.happenedOn) }.getOrDefault(r.happenedOn)
    return shortTime(r.happenedAt)?.let { "$day, $it" } ?: day
}

/** How a bank is written: "BML". */
fun bankName(bank: String): String = bank.uppercase()
