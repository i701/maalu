package app.maalu.data

import java.time.LocalDate
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class PeriodLogicTest {
    private fun span(from: String, to: String) = Span(LocalDate.parse(from), LocalDate.parse(to))

    @Test fun aPeriodIsNamedByItsMonthOrItsDays() {
        assertEquals("October 2026", span("2026-10-01", "2026-10-31").label())
        assertEquals("25 Dec – 24 Jan", span("2026-12-25", "2027-01-24").label())
        assertEquals(
            "January 2027 (25 Dec – 24 Jan)",
            MonthlyPoint("2027-01", "0", "0", "2026-12-25", "2027-01-24").title(),
        )
        assertEquals("March 2026", MonthlyPoint("2026-03", "0", "0").title())
        // an older server sends no days: its months are calendar months
        assertEquals(span("2026-02-01", "2026-02-28"), MonthlyPoint("2026-02", "0", "0").span())
    }

    @Test fun aCustomRangeShowsItsYearsAndSaysWhatItIsHeldAgainst() {
        assertEquals("1 Jan 2025 – 1 Jan 2026", span("2025-01-01", "2026-01-01").label(withYear = true))
        assertEquals("October 2026", span("2026-10-01", "2026-10-31").label(withYear = true))
        assertEquals("last month", comparedWith(span("2026-10-01", "2026-10-31"), custom = false))
        assertEquals("last period", comparedWith(span("2026-12-25", "2027-01-24"), custom = false))
        assertEquals("the 10 days before", comparedWith(span("2026-03-01", "2026-03-10"), custom = true))
        assertEquals("the day before", comparedWith(span("2026-03-01", "2026-03-01"), custom = true))
    }

    @Test fun aRangeIsHeldAgainstTheSameNumberOfDaysBefore() {
        assertEquals(span("2026-02-19", "2026-02-28"), span("2026-03-01", "2026-03-10").before())
    }

    @Test fun aBackwardsOrTooLongRangeIsRefused() {
        assertTrue(span("2026-02-01", "2026-02-01").isUsableRange())
        assertFalse(span("2026-02-02", "2026-02-01").isUsableRange())
        assertFalse(span("2025-01-01", "2026-02-05").isUsableRange())
    }
}
