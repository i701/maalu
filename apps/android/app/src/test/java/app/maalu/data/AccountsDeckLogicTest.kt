package app.maalu.data

import org.junit.Assert.assertEquals
import org.junit.Test

class AccountsDeckLogicTest {
    private fun acc(name: String, group: String, balance: String, base: String = balance, currency: String = "MVR", liability: Boolean = false, limit: String? = null) =
        Account(id = name, name = name, group = group, currency = currency, balance = balance, baseBalance = base, isLiability = liability, creditLimit = limit)

    private val current = acc("BML Current", "accounts", "-2710.00")
    private val mib = acc("MIB Current", "accounts", "1090.00")
    private val usd = acc("BML USD", "accounts", "13.39", base = "206.47", currency = "USD")

    @Test fun netWorthSaysWhatIsOwedAndOverdrawn() {
        val summary = AccountSummary(assets = "14283.21", liabilities = "0", total = "11573.21", currency = "MVR")
        assertEquals("You're worth [MVR 11,573.21] across [3 accounts]. [1] is overdrawn.", netWorthSentence(summary, listOf(current, mib, usd)))
        // the API's liabilities are what is owed, so a debt is above zero and a card in credit below it
        val owing = AccountSummary(assets = "5000", liabilities = "1200", total = "3800", currency = "MVR")
        assertEquals("You're worth [MVR 3,800.00] across [1 account]. You owe [MVR 1,200.00].", netWorthSentence(owing, listOf(mib)))
        val credit = AccountSummary(assets = "5000", liabilities = "-200", total = "5200", currency = "MVR")
        assertEquals("You're worth [MVR 5,200.00] across [1 account].", netWorthSentence(credit, listOf(mib)))
        // an account left out of the stats is in neither count
        assertEquals("You're worth [MVR 3,800.00] across [1 account]. You owe [MVR 1,200.00].", netWorthSentence(owing, listOf(mib, mib.copy(id = "x", excludeFromStats = true))))
        assertEquals("You're worth [MVR 3,800.00] across [1 account]. You owe [MVR 1,200.00].", netWorthSentence(owing, listOf(mib, current.copy(excludeFromStats = true))))
    }

    @Test fun anAccountSaysItsBalance() {
        assertEquals("[BML Current] is overdrawn by [MVR 2,710.00].", accountBalanceSentence(current, "MVR"))
        assertEquals("[BML USD] holds [USD 13.39]. That's about [MVR 206.47].", accountBalanceSentence(usd, "MVR"))
        assertEquals("You owe [MVR 4,000.00] on [Visa]. That's [80%] of its limit.", accountBalanceSentence(acc("Visa", "card", "-4000", liability = true, limit = "5000"), "MVR"))
        assertEquals("This period [MVR 9,850.00] went out and [MVR 5,710.00] came in.", inOutSentence("5710", "9850", "MVR"))
    }

    private fun statement(state: String, remaining: String, days: Int) = CardStatement(
        accountId = "v", currency = "MVR", statementDay = 3, dueDay = 25, closedOn = "2026-12-03", dueOn = "2026-12-25",
        statementBalance = "4000", paidSince = "0", remaining = remaining, spentSince = "0", owedNow = "4000", state = state, daysUntilDue = days,
    )

    @Test fun aStatementSaysWhatToPayAndWhen() {
        assertEquals("Pay [MVR 4,000.00] by [25 Dec], [in 13 days].", statementSentence(statement("due", "4000", 13)))
        assertEquals("Pay [MVR 4,000.00] by [25 Dec], [tomorrow].", statementSentence(statement("due", "4000", 1)))
        assertEquals("Pay [MVR 4,000.00]. It's [2 days] overdue.", statementSentence(statement("overdue", "4000", -2)))
        assertEquals("The statement that closed on [3 Dec] is [paid].", statementSentence(statement("paid", "0", 13)))
    }

    @Test fun cardsSayWhatSpendsFromTheAccount() {
        fun card(name: String, account: String, repay: String? = null) = Card(id = name, name = name, lastDigits = "4821", kind = if (repay != null) "credit" else "debit", account = NameRef(account, id = account), repayAccount = repay?.let { NameRef(it, id = it) })
        val all = listOf(card("Visa", "BML Current"), card("Amex", "Amex account", repay = "BML Current"))
        assertEquals("[Visa ••4821] spends from [BML Current]. [Amex ••4821] is repaid from it.", cardsSentence(current, cardsOf(all, "BML Current")))
        assertEquals("No debit card is added to [MIB Current] yet.", cardsSentence(mib, cardsOf(all, "MIB Current")))
    }

    private fun goal(percent: Int, remaining: String, reached: Boolean = false) =
        Goal(id = "g", name = "Emergency fund", currency = "MVR", saved = "8500", targetAmount = "30000", percent = percent, reached = reached, remaining = remaining)

    @Test fun anAccountPartSaysHowItMoved() {
        assertEquals("[BML Current] is overdrawn by [MVR 2,710.00]. It's down [MVR 300.00] in 30 days.", accountPartSentence(current, "MVR", listOf("-2410", "-2710"), null))
        assertEquals("[MIB Current] holds [MVR 1,090.00]. It hasn't moved in 30 days.", accountPartSentence(mib, "MVR", listOf("1090", "1090"), null))
        assertEquals("[MIB Savings] holds [MVR 8,500.00]. That's [28%] of [Emergency fund].", accountPartSentence(acc("MIB Savings", "savings", "8500").copy(transactionCount = 2), "MVR", null, goal(28, "21500")))
        assertEquals("[BML USD] holds [USD 13.39]. That's about [MVR 206.47].", accountPartSentence(usd, "MVR", listOf("45.40", "13.39"), null))
        assertEquals("[okoko] is empty. Nothing has gone through it yet.", accountPartSentence(acc("okoko", "savings", "0"), "MVR", null, null))
        val visa = acc("Visa", "card", "-4000", liability = true, limit = "5000")
        assertEquals("You owe [MVR 4,000.00] on [Visa]. That's [80%] of its limit. That's [MVR 500.00] more than 30 days ago.", accountPartSentence(visa.copy(transactionCount = 3), "MVR", listOf("-3500", "-4000"), null))
        // an overpaid card holds a credit, and a credit that shrank is a fall, not more owed
        val overpaid = acc("Visa", "card", "100", liability = true, limit = "5000").copy(transactionCount = 3)
        assertEquals("[Visa] holds [MVR 100.00]. It's down [MVR 100.00] in 30 days.", accountPartSentence(overpaid, "MVR", listOf("200", "100"), null))
        assertEquals(true, visa.owes()); assertEquals(false, overpaid.owes())
        // a repayment dated ahead is in the balance but not yet in the line: the change is from the balance stated
        assertEquals(
            "You owe [MVR 3,000.00] on [Visa]. That's [60%] of its limit. That's [MVR 500.00] less than 30 days ago.",
            accountPartSentence(visa.copy(balance = "-3000", baseBalance = "-3000", transactionCount = 3), "MVR", listOf("-3500", "-4000"), null),
        )
    }

    @Test fun anAccountShowsUpToThreeFacts() {
        assertEquals(
            listOf(Fact("30 days ago", "MVR 1,500.00"), Fact("Change", "-MVR 410.00", FactTone.Bad)),
            accountFacts(mib, "MVR", listOf("1500", "1090"), null),
        )
        assertEquals(
            listOf(Fact("In MVR", "MVR 206.47"), Fact("Rate", "15.42 MVR"), Fact("30 days ago", "USD 45.40")),
            accountFacts(usd.copy(exchangeRate = "15.4200"), "MVR", listOf("45.40", "13.39"), null),
        )
        assertEquals(
            listOf(Fact("Limit used", "80%", FactTone.Bad), Fact("Limit", "MVR 5,000.00")),
            accountFacts(acc("Visa", "card", "-4000", liability = true, limit = "5000"), "MVR", null, null),
        )
        assertEquals(listOf(Fact("Goal", "MVR 30,000.00"), Fact("To go", "MVR 21,500.00")), accountFacts(mib, "MVR", null, goal(28, "21500")))
        assertEquals(emptyList<Fact>(), accountFacts(mib, "MVR", listOf("1090", "1090"), null))
    }

    @Test fun anAccountsLineAndGoal() {
        assertEquals("Bank account", accountLine(current.copy(accountNumber = "7770000000001"), "MVR"))
        assertEquals("BML · Bank account · USD", accountLine(usd.copy(bank = "BML", accountNumber = "0003"), "MVR"))
        assertEquals("Your [Emergency fund] follows this account. It's [28%] of the way, [MVR 21,500.00] to go.", accountGoalSentence(goal(28, "21500")))
        assertEquals("Your [Emergency fund] follows this account, and it's [reached].", accountGoalSentence(goal(100, "0", reached = true)))
    }

    @Test fun aRowSaysWhatItIsLeftOutOf() {
        val none = emptySet<String>()
        assertEquals(null, leftOutOf(mib, none))
        // savings are not spent from unless the person says so, and a goal keeps the account it follows apart
        assertEquals("Not in Available to spend", leftOutOf(acc("MIB Savings", "savings", "8500"), none))
        assertEquals(null, leftOutOf(acc("MIB Savings", "savings", "8500").copy(spendable = true), none))
        assertEquals("Not in Available to spend", leftOutOf(mib, setOf("MIB Current")))
        assertEquals("Not in net worth or Available to spend", leftOutOf(mib.copy(excludeFromStats = true), none))
        // what is owed is never money to spend, so a card says nothing unless it is left out of net worth
        val card = acc("BML Visa", "card", "-500", liability = true)
        assertEquals(null, leftOutOf(card, none))
        assertEquals("Not in net worth", leftOutOf(card.copy(excludeFromStats = true), none))
    }
}
