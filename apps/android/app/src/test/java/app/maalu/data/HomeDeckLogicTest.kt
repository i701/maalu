package app.maalu.data

import org.junit.Assert.assertEquals
import org.junit.Test
import java.math.BigDecimal
import java.time.LocalDate

class HomeDeckLogicTest {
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
        assertEquals("Nothing due", dueWords(emptyList()))
        val rent = Transaction("1", "expense", "3200", "MVR", "Housing", date = "2026-12-15", description = "Rent")
        val pay = Transaction("2", "income", "9000", "MVR", "Salary", date = "2026-12-15")
        assertEquals("Nothing due", dueWords(listOf(pay)))
        assertEquals("Rent due, MVR 3,200.00", dueWords(listOf(rent, pay)))
        assertEquals("Rent due, MVR 3,200.00, and 1 more", dueWords(listOf(rent, rent.copy(id = "3"))))
    }
}
