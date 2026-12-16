package app.maalu.data

import org.junit.Assert.assertEquals
import org.junit.Test
import java.math.BigDecimal
import java.time.LocalDate

class HomeDeckLogicTest {
    @Test fun anExactHeroKeepsTheCents() {
        assertEquals("4.65", heroExact(BigDecimal("4.6500")))
        assertEquals("-2,712.00", heroExact(BigDecimal("-2712.0000")))
        assertEquals("143,456.78", heroExact(BigDecimal("143456.7750")))
    }

    @Test fun heroNumbersAreWholeUntilTheyGetLong() {
        assertEquals("8,240", heroNumber(BigDecimal("8240.5000")))
        assertEquals("8,241", heroNumber(BigDecimal("8240.7500")))
        assertEquals("-3,120", heroNumber(BigDecimal("-3120.0000")))
        assertEquals("99,999", heroNumber(BigDecimal("99999.40")))
        assertEquals("143.4K", heroNumber(BigDecimal("143420.00")))
        assertEquals("100K", heroNumber(BigDecimal("100000")))
        assertEquals("2.1M", heroNumber(BigDecimal("2140000")))
    }

    @Test fun perDayCountsTodayAndTheLastDay() {
        val today = LocalDate.parse("2026-12-11")
        assertEquals(14L, daysLeft(today, LocalDate.parse("2026-12-24")))
        assertEquals(BigDecimal("588.61"), perDay(BigDecimal("8240.5000"), today, LocalDate.parse("2026-12-24")))
        // on the period's last day, or past it, everything left is for today
        assertEquals(BigDecimal("500.00"), perDay(BigDecimal("500"), today, today))
        assertEquals(BigDecimal("500.00"), perDay(BigDecimal("500"), today, today.minusDays(3)))
    }

    @Test fun dueDatesReadAsWords() {
        val today = LocalDate.parse("2026-12-11")
        assertEquals("Overdue since 8 Dec", dueWhen(LocalDate.parse("2026-12-08"), today))
        assertEquals("Today", dueWhen(today, today))
        assertEquals("Tomorrow", dueWhen(today.plusDays(1), today))
        assertEquals("In 3 days", dueWhen(today.plusDays(3), today))
        assertEquals("20 Dec", dueWhen(LocalDate.parse("2026-12-20"), today))
    }

    @Test fun pastDatesReadAsWords() {
        val today = LocalDate.parse("2026-12-11")
        assertEquals("today", whenWas(today, today))
        assertEquals("yesterday", whenWas(today.minusDays(1), today))
        assertEquals("on 8 Dec", whenWas(LocalDate.parse("2026-12-08"), today))
    }

    @Test fun pickedDaysSayWhatTheyHold() {
        assertEquals("Nothing spent", spentWords(BigDecimal("0.0000"), "MVR"))
        assertEquals("Spent MVR 120.50", spentWords(BigDecimal("120.5000"), "MVR"))
        assertEquals("Nothing due", dueWords(null, 0))
        val rent = Transaction("1", "expense", "3200", "MVR", "Housing", date = "2026-12-15", description = "Rent")
        assertEquals("Rent due, MVR 3,200.00", dueWords(rent, 1))
        // the count is every match, not only the page that came back
        assertEquals("Rent due, MVR 3,200.00, and 50 more", dueWords(rent, 51))
    }

    @Test fun aSentenceMarksMoneyNamesAndCounts() {
        val runs = sentenceRuns("Over the last [3 months] you spent [MVR 43.86K]. [Renovation] took the most, [MVR 9.1K].")
        assertEquals(
            listOf(
                SentenceRun("Over the last "), SentenceRun("3 months", MarkKind.Count), SentenceRun(" you spent "),
                SentenceRun("MVR 43.86K", MarkKind.Money, lead = true), SentenceRun(". "), SentenceRun("Renovation", MarkKind.Name),
                SentenceRun(" took the most, "), SentenceRun("MVR 9.1K", MarkKind.Money), SentenceRun("."),
            ),
            runs,
        )
        assertEquals(MarkKind.Money, markKind("-MVR 10.15K"))
        assertEquals(MarkKind.Count, markKind("1"))
        // the first figure leads, a percentage as much as money
        assertEquals(listOf(true, false, false), sentenceRuns("You're [63%] of the way to [New phone]. [MVR 5.5K] to go.").filter { it.kind != null }.map { it.lead })
        assertEquals(listOf(SentenceRun("Nothing marked.")), sentenceRuns("Nothing marked."))
    }

    @Test fun aPartShowsTheRowsThatFit() {
        // 400 of room, 80% used: 320 holds five 48-high rows 20 apart (5 * 48 + 4 * 20 = 320) and not six (388)
        assertEquals(5, rowsThatFit(400f, 48f, 20f, count = 15))
        assertEquals(4, rowsThatFit(380f, 48f, 20f, count = 15))
        assertEquals(2, rowsThatFit(400f, 48f, 20f, count = 2))
        assertEquals(1, rowsThatFit(40f, 48f, 20f, count = 15))
        assertEquals(0, rowsThatFit(400f, 48f, 20f, count = 0))
        // an unbounded room (a scrolling part) shows them all
        assertEquals(9, rowsThatFit(Float.POSITIVE_INFINITY, 48f, 20f, count = 9))
    }
}
