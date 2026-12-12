package app.maalu.data

import org.junit.Assert.assertEquals
import org.junit.Test
import java.math.BigDecimal
import java.time.LocalDate

class BudgetDeckLogicTest {
    private val today = LocalDate.parse("2026-12-12")
    private fun line(name: String, activity: String, amount: String, available: String, percent: Int, status: String, kind: String? = null, cats: List<String> = listOf(name)) =
        BudgetLine(id = name, name = name, activity = activity, amount = amount, available = available, percent = percent, status = status, kind = kind, categories = cats.map { IdName(it, it) })
    private val groceries = line("Groceries", "3603.34", "1600", "-2003.34", 225, "over", kind = "need")
    private fun budget(available: String, attention: Int, current: Boolean = true) = Budget(
        currency = "MVR", period = BudgetPeriod("2026-11-28", "2026-12-27", isCurrent = current),
        totals = BudgetTotals(activity = "5131.88", amount = "3600", available = available, percent = 142, status = "over"),
        lines = listOf(groceries), attention = attention,
    )

    @Test fun theBudgetSaysHowFarOverOrWhatIsLeft() {
        assertEquals("You're [MVR 1,531.88] over your budget, with [16 days] to go. [3 limits] need a look.", budgetSentence(budget("-1531.88", 3), today))
        assertEquals("You have [MVR 400.00] left of [MVR 3,600.00], with [16 days] to go. [1 limit] needs a look.", budgetSentence(budget("400", 1), today))
        // a past period has no days to go
        assertEquals("You're [MVR 1,531.88] over your budget.", budgetSentence(budget("-1531.88", 0, current = false), today))
        assertEquals("You haven't set any limits yet. Add one with +.", budgetSentence(budget("0", 0).copy(lines = emptyList()), today))
        assertEquals("Starts on the 28th · warns at 55%", budgetSettingsShort(budget("0", 0).copy(periodStartDay = 28, warnPercent = 55)))
        assertEquals("Starts on the 1st · warns at 80%", budgetSettingsShort(budget("0", 0)))
    }

    @Test fun aLimitSaysWhereItStands() {
        assertEquals("Monthly limit · a need · Groceries", limitLine(groceries))
        assertEquals("Monthly limit · a want · 3 categories", limitLine(line("Fun", "275", "900", "625", 30, "ok", kind = "want", cats = listOf("a", "b", "c"))))
        assertEquals("[Groceries] is over its limit by [MVR 2,003.34], with [16 days] to go.", limitSentence("Groceries", "-2003.34", "over", "MVR", 16, null))
        assertEquals(
            "[Getting around] is close to its limit, with [MVR 145.00] left. That's about [MVR 9.06] a day.",
            limitSentence("Getting around", "145", "warning", "MVR", 16, BigDecimal("9.06")),
        )
        assertEquals("[Fun] is on track, with [MVR 625.00] left.", limitSentence("Fun", "625", "ok", "MVR", null, null))
        assertEquals(
            listOf(Fact("Over by", "MVR 2,003.34", FactTone.Bad), Fact("Days left", "16")),
            limitFacts("-2003.34", 225, "over", "0", "MVR", 16, null),
        )
        assertEquals(
            listOf(Fact("Left", "MVR 625.00", FactTone.Good), Fact("A day", "MVR 39.06"), Fact("Used", "30%")),
            limitFacts("625", 30, "ok", "0", "MVR", 16, BigDecimal("39.06")),
        )
    }

    @Test fun aGoalSaysWhatItNeeds() {
        val holiday = Goal(
            id = "h", name = "Holiday", currency = "MVR", saved = "4000", targetAmount = "12000", percent = 33, remaining = "8000",
            account = IdName("b", "BML Savings"), targetDate = "2027-05-26", monthsLeft = 6, neededPerMonth = "1333.33",
        )
        assertEquals("Savings goal · follows BML Savings", goalLine(holiday))
        assertEquals("Savings goal · by 25 Jul 2027", goalLine(holiday.copy(account = null, targetDate = "2027-07-25")))
        assertEquals("Your [Holiday] needs [MVR 1,333.33] a month to be full by [26 May].", goalSentence(holiday))
        assertEquals("Your [Holiday] is [33%] of the way, with [MVR 8,000.00] to go.", goalSentence(holiday.copy(targetDate = null)))
        assertEquals("You've reached your [Holiday] goal.", goalSentence(holiday.copy(reached = true)))
        assertEquals(listOf("Dec", "Jan", "Feb", "Mar", "Apr", "May"), goalMonths(holiday, today))
        assertEquals("Holiday · by 26 May", goalCaption(holiday))
        assertEquals("Holiday · MVR 8,000.00 to go", goalCaption(holiday.copy(targetDate = null)))
        val fund = holiday.copy(id = "e", name = "Emergency fund", saved = "8500", targetAmount = "30000", targetDate = null, neededPerMonth = null, account = null)
        assertEquals("Your goals hold [MVR 12,500.00] of [MVR 42,000.00]. [Holiday] needs [MVR 1,333.33] a month to be full by [26 May].", goalsSentence(listOf(fund, holiday)))
        assertEquals("Your [Holiday] needs [MVR 1,333.33] a month to be full by [26 May].", goalsSentence(listOf(holiday)))
    }

    @Test fun aTileSaysHowMuchIsSolid() {
        assertEquals("Groceries · over by MVR 2,003.34", limitCaption("Groceries", "-2003.34", "MVR"))
        assertEquals("Getting around · MVR 145.00 left", limitCaption("Getting around", "145", "MVR"))
        // past the limit the solid part ends where the limit does, along what was spent
        assertEquals(TileShare(0.444f, over = true), limitTileShare(BigDecimal("3603.34"), BigDecimal("1600")).let { it.copy(solid = Math.round(it.solid * 1000) / 1000f) })
        assertEquals(TileShare(0.71f, over = false), limitTileShare(BigDecimal("355"), BigDecimal("500")))
        assertEquals(TileShare(0f, over = false), limitTileShare(BigDecimal("0"), BigDecimal("0")))
    }
}
