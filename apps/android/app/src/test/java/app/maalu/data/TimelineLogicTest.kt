package app.maalu.data

import org.junit.Assert.assertEquals
import org.junit.Test
import java.time.LocalDate

class TimelineLogicTest {
    private fun tx(id: String, time: String?) = Transaction(id, "expense", "10", "MVR", "Food", date = "2026-12-12", time = time)

    @Test fun theRulerRunsFromAnHourAfterTheLatestToAnHourBeforeTheEarliest() {
        val hours = timelineHours(listOf(tx("a", "09:15:00"), tx("b", "11:40:00"), tx("c", null), tx("d", "11:05:00")))
        assertEquals(listOf(12, 11, 10, 9, 8), hours.map { it.hour })
        // the latest first within an hour; the empty hour between stays, the untimed one is left for Any time
        assertEquals(listOf("b", "d"), hours.first { it.hour == 11 }.items.map { it.id })
        assertEquals(emptyList<String>(), hours.first { it.hour == 10 }.items.map { it.id })
        assertEquals(listOf("a"), hours.first { it.hour == 9 }.items.map { it.id })
    }

    @Test fun theRulerStopsAtTheEndsOfTheDay() {
        assertEquals(listOf(23, 22), timelineHours(listOf(tx("a", "23:59:00"))).map { it.hour }.take(2))
        assertEquals(listOf(1, 0), timelineHours(listOf(tx("a", "00:10:00"))).map { it.hour })
        assertEquals(emptyList<Int>(), timelineHours(listOf(tx("a", null))).map { it.hour })
    }

    @Test fun theStripReachesAYearBackAndTwoMonthsAhead() {
        val days = timelineDays(LocalDate.parse("2026-12-12"))
        assertEquals(LocalDate.parse("2025-12-12"), days.first())
        assertEquals(LocalDate.parse("2027-02-10"), days.last())
        assertEquals(426, days.size)
    }

    @Test fun theDaySaysWhatWentOutAndCameIn() {
        val z = java.math.BigDecimal.ZERO
        assertEquals("You spent [MVR 120.50].", timelineSentence(false, false, java.math.BigDecimal("120.5"), z, "MVR"))
        assertEquals("You've spent [MVR 45.00] so far.\n[MVR 900.00] came in.", timelineSentence(true, false, java.math.BigDecimal("45"), java.math.BigDecimal("900"), "MVR"))
        assertEquals("Nothing spent so far.", timelineSentence(true, false, z, z, "MVR"))
        assertEquals("Nothing spent.", timelineSentence(false, false, z, z, "MVR"))
        assertEquals("Still to come.", timelineSentence(false, true, z, z, "MVR"))
    }

    @Test fun longQuietStretchesFoldIntoOneBreak() {
        // busy at 07 and 22: the hours between fold, the lone empty ones at the ends stay
        val lines = foldQuiet(timelineHours(listOf(tx("night", "22:30:00"), tx("morning", "07:10:00"))))
        assertEquals(5, lines.size)
        assertEquals(23, (lines[0] as RulerLine.Hour).hour.hour)
        assertEquals(listOf("night"), (lines[1] as RulerLine.Hour).hour.items.map { it.id })
        val quiet = lines[2] as RulerLine.Quiet
        assertEquals(21 to 8, quiet.latest to quiet.earliest)
        assertEquals("8 AM–10 PM", quiet.label)
        assertEquals(listOf("morning"), (lines[3] as RulerLine.Hour).hour.items.map { it.id })
        assertEquals(6, (lines[4] as RulerLine.Hour).hour.hour)
        // a single empty hour between two busy ones is not folded
        assertEquals(0, foldQuiet(timelineHours(listOf(tx("a", "11:00:00"), tx("b", "09:00:00")))).count { it is RulerLine.Quiet })
    }

    @Test fun timesReadOnTheTwelveHourClock() {
        assertEquals(listOf("12 AM", "7 AM", "12 PM", "3 PM", "11 PM", "12 AM"), listOf(0, 7, 12, 15, 23, 24).map(::hourLabel))
        assertEquals("7:41" to "AM", clockLabel("07:41:00"))
        assertEquals("12:05" to "PM", clockLabel("12:05"))
        assertEquals("12:30" to "AM", clockLabel("00:30:00"))
        assertEquals(null, clockLabel(null))
    }
}
