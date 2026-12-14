package app.maalu.data

import java.math.BigDecimal

// The words of the Accounts deck and an account's page, apart from the drawing so they can be tested. Figures go in `[chips]`.

private fun dec(s: String?): BigDecimal = s?.toBigDecimalOrNull() ?: BigDecimal.ZERO

/** An account that holds your money but has gone below zero; a card or a loan below zero is only owed. */
fun Account.isOverdrawn(): Boolean = !isLiability && dec(balance).signum() < 0

/** A card or a loan below zero, which is money owed; one above zero has been overpaid and holds a credit. */
fun Account.owes(): Boolean = isLiability && dec(balance).signum() < 0

private fun count(n: Int, one: String, many: String) = "$n ${if (n == 1) one else many}"

/**
 * The net worth part: what you're worth across the accounts it counts (the API leaves out those excluded from the stats), what you
 * owe, and how many are overdrawn. The API's liabilities are what is owed, so below zero they are a credit and say nothing.
 */
fun netWorthSentence(summary: AccountSummary, accounts: List<Account>): String {
    val owed = dec(summary.liabilities)
    // both counts are of the accounts net worth is made of; the deck still shows the others
    val counted = accounts.filterNot { it.excludeFromStats }
    val over = counted.count { it.isOverdrawn() }
    return "You're worth [${formatMoney(summary.total, summary.currency)}] across [${count(counted.size, "account", "accounts")}]." +
        (if (owed.signum() > 0) " You owe [${formatMoney(owed.toPlainString(), summary.currency)}]." else "") +
        (if (over > 0) " [$over] ${if (over == 1) "is" else "are"} overdrawn." else "")
}

/**
 * An account page's first part: what it holds, how far it is overdrawn, or what is owed on it (and for a card, how much of its limit
 * that is); a foreign account adds what that is in [baseCurrency].
 */
fun accountBalanceSentence(a: Account, baseCurrency: String?): String {
    val bal = dec(a.balance)
    val amount = formatMoney(bal.abs().toPlainString(), a.currency)
    val head = when {
        a.owes() -> "You owe [$amount] on [${a.name}]." + (creditUsage(a.balance, a.creditLimit)?.let { " That's [${it.percent}%] of its limit." } ?: "")
        bal.signum() < 0 -> "[${a.name}] is overdrawn by [$amount]."
        else -> "[${a.name}] holds [$amount]."
    }
    val base = if (baseCurrency != null && a.currency != baseCurrency) " That's about [${formatMoney(dec(a.baseBalance).abs().toPlainString(), baseCurrency)}]." else ""
    return head + base
}

/** What went through an account this period (the page leaves the part out when nothing did). */
fun inOutSentence(income: String, expense: String, currency: String): String =
    "This period [${formatMoney(dec(expense).toPlainString(), currency)}] went out and [${formatMoney(dec(income).toPlainString(), currency)}] came in."

/** A card's statement part: what to pay and by when, how overdue it is, or that nothing is owed. */
fun statementSentence(s: CardStatement): String {
    val pay = formatMoney(s.remaining, s.currency)
    return when (s.state) {
        "none" -> "Nothing was owed when the statement closed on [${shortDate(s.closedOn)}]."
        "paid" -> "The statement that closed on [${shortDate(s.closedOn)}] is [paid]."
        "overdue" -> "Pay [$pay]. It's [${count(-s.daysUntilDue, "day", "days")}] overdue."
        else -> "Pay [$pay] by [${shortDate(s.dueOn)}], [" + when (s.daysUntilDue) { 0 -> "today"; 1 -> "tomorrow"; else -> "in ${s.daysUntilDue} days" } + "]."
    }
}

/** An account's cards part: the cards that spend from it (or, for a credit card account, make up its debt) and the ones it repays. */
fun cardsSentence(a: Account, cards: CardsOf): String {
    val credit = a.group == "card"
    val own = when (cards.own.size) {
        0 -> "No ${if (credit) "card" else "debit card"} is added to [${a.name}] yet."
        1 -> if (credit) "[${cards.own[0].text()}] is the card behind [${a.name}]." else "[${cards.own[0].text()}] spends from [${a.name}]."
        else -> if (credit) "[${cards.own.size} cards] make up what's owed on [${a.name}]." else "[${cards.own.size} cards] spend from [${a.name}]."
    }
    val repaid = when (cards.repaid.size) {
        0 -> ""
        1 -> " [${cards.repaid[0].text()}] is repaid from it."
        else -> " [${cards.repaid.size} credit cards] are repaid from it."
    }
    return own + repaid
}

/** One account of a group, for the line above its part: "Bank account", "Credit card". */
fun kindLabel(group: String): String = when (group) {
    "accounts" -> "Bank account"
    "card" -> "Credit card"
    "loan" -> "Loan"
    "overdrafts" -> "Overdraft"
    "investments" -> "Investment"
    "others" -> "Other"
    else -> groupLabel(group)
}

/** The line above an account: "BML · Bank account", with its currency when it isn't [base]; its number goes under it in full. */
fun accountLine(a: Account, base: String?): String = listOfNotNull(
    a.bank?.takeIf { it.isNotBlank() }, kindLabel(a.group), a.currency.takeIf { base != null && it != base },
).joinToString(" · ")



/**
 * How far the balance now is from where the trend starts, 30 days back; null without a trend. It is measured from the balance the
 * sentence states, not the trend's last point, which leaves out a posted transaction dated ahead.
 */
fun balanceChange(a: Account, trend: List<String>?): BigDecimal? = trend?.takeIf { it.size >= 2 }?.let { dec(a.balance) - dec(it.first()) }

/**
 * An account's part on Accounts: what it holds, owes or is overdrawn by, then the goal it follows or how it moved in 30 days. An empty
 * account says so; a foreign one stops at what it comes to in [base].
 */
fun accountPartSentence(a: Account, base: String?, trend: List<String>?, goal: Goal?): String {
    if (dec(a.balance).signum() == 0 && a.transactionCount == 0) return "[${a.name}] is empty. Nothing has gone through it yet."
    val head = accountBalanceSentence(a, base)
    if (base != null && a.currency != base) return head
    if (goal != null && !goal.reached) return "$head That's [${goal.percent}%] of [${goal.name}]."
    val change = balanceChange(a, trend) ?: return head
    val money = formatMoney(change.abs().toPlainString(), a.currency)
    return head + when {
        change.signum() == 0 -> " It hasn't moved in 30 days."
        // on a card or a loan that was and still is in debt, the balance is what's owed, below zero; a credit or a move across zero
        // reads as the plain change in the balance
        a.isLiability && dec(trend?.first()).signum() <= 0 && dec(a.balance).signum() <= 0 ->
            if (change.signum() < 0) " That's [$money] more than 30 days ago." else " That's [$money] less than 30 days ago."
        change.signum() > 0 -> " It's up [$money] in 30 days."
        else -> " It's down [$money] in 30 days."
    }
}

enum class FactTone { Plain, Good, Bad }

/** A small figure under an account's line: "30 days ago", "MVR 1,500.00". */
data class Fact(val label: String, val value: String, val tone: FactTone = FactTone.Plain)

/** Up to three facts about an account: a card's limit, the goal it follows, a foreign balance in [base], then its 30 days. */
fun accountFacts(a: Account, base: String?, trend: List<String>?, goal: Goal?): List<Fact> = buildList {
    creditUsage(a.balance, a.creditLimit)?.let { u ->
        add(Fact("Limit used", "${u.percent}%", if (u.percent >= 80) FactTone.Bad else FactTone.Plain))
        add(Fact("Limit", formatMoney(u.limit.toPlainString(), a.currency)))
    }
    goal?.let { g ->
        add(Fact("Goal", formatMoney(g.targetAmount, g.currency)))
        if (!g.reached) add(Fact("To go", formatMoney(g.remaining, g.currency)))
    }
    if (base != null && a.currency != base) {
        add(Fact("In $base", formatMoney(a.baseBalance, base)))
        add(Fact("Rate", "${tidyRate(a.exchangeRate)} $base"))
    }
    // a balance that didn't move is already said in the sentence
    balanceChange(a, trend)?.takeIf { it.signum() != 0 }?.let { c ->
        add(Fact("30 days ago", formatMoney(dec(trend?.first()).toPlainString(), a.currency)))
        add(Fact("Change", (if (c.signum() > 0) "+" else "") + formatMoney(c.toPlainString(), a.currency), when (c.signum()) { 1 -> FactTone.Good; -1 -> FactTone.Bad; else -> FactTone.Plain }))
    }
}.take(3)

/** The goal an account's balance counts toward, on its page. */
fun accountGoalSentence(g: Goal): String =
    if (g.reached) "Your [${g.name}] follows this account, and it's [reached]."
    else "Your [${g.name}] follows this account. It's [${g.percent}%] of the way, [${formatMoney(g.remaining, g.currency)}] to go."

/**
 * What an account's row under net worth says it is left out of, as the API counts: an account left out of the stats is in neither
 * net worth nor Available to spend (which counts only the accounts net worth is made of); one that holds money but isn't spent from,
 * or that a goal follows ([followed]), is in net worth only. Null when it counts in both, or for what is owed in net worth, which is
 * never money to spend.
 */
fun leftOutOf(a: Account, followed: Set<String>): String? = when {
    a.excludeFromStats -> if (a.isLiability) "Not in net worth" else "Not in net worth or Available to spend"
    a.isLiability -> null
    !(a.spendable ?: spendableByGroup(a.group)) || a.id in followed -> "Not in Available to spend"
    else -> null
}
