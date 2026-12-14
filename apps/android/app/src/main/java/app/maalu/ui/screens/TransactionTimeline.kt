@file:OptIn(ExperimentalFoundationApi::class)

package app.maalu.ui.screens

import app.maalu.ui.theme.incomeInk
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.IntrinsicSize
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyListScope
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.RadioButtonUnchecked
import androidx.compose.material.icons.outlined.Schedule
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.luminance
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import app.maalu.data.RulerLine
import app.maalu.data.Totals
import app.maalu.data.Transaction
import app.maalu.data.clockLabel
import app.maalu.data.foldQuiet
import app.maalu.data.hourLabel
import app.maalu.data.hourOf
import app.maalu.data.timelineHours
import app.maalu.data.timelineSentence
import app.maalu.ui.components.MoneyText
import java.math.BigDecimal
import java.time.LocalDate

// Transactions as a timeline (Settings > Transactions): one day at a time on the stage, picked on Home's day wheel, its transactions
// down an hour ruler. After iOS's timeline, drawn in the stage's canvas style, with a ruler after a planner's: a line down the left
// that bows out to each transaction's time, and rest bands where nothing happened.

/**
 * The timeline's head, as Home's Available part says its day: the day, then what was spent on it in a sentence. Planned rows have
 * no totals, so then only the day is named.
 */
@Composable
internal fun TimelineHead(shown: LocalDate, today: LocalDate, totals: Totals?) {
    Row(Modifier.fillMaxWidth().padding(start = 22.dp, end = 8.dp, top = 8.dp, bottom = 12.dp), verticalAlignment = Alignment.CenterVertically) {
        Column(Modifier.weight(1f).semantics(mergeDescendants = true) { liveRegion = LiveRegionMode.Polite }, verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Text(if (shown == today) "Today" else dayName(shown), style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
            if (totals != null) {
                val spent = totals.expense.toBigDecimalOrNull() ?: BigDecimal.ZERO
                val income = totals.income.toBigDecimalOrNull() ?: BigDecimal.ZERO
                // the sentence names what was spent, then what came in, each only when there is some: their figures take the
                // colours the amounts below them take
                val tones = if (shown > today) emptyList() else listOfNotNull(
                    MaterialTheme.colorScheme.error.takeIf { spent.signum() != 0 },
                    incomeInk().takeIf { income.signum() > 0 },
                )
                Sentence(timelineSentence(shown == today, shown > today, spent, income, totals.currency), tones)
            }
        }
    }
}

/**
 * The day's transactions down the ruler (night at the top), each beside its time, empty hours as rest bands and long empty stretches
 * folded into one break, then those with no time under "Any time". [nowHour] lights the current hour when the day is today.
 */
internal fun LazyListScope.timelineItems(
    transactions: List<Transaction>, nowHour: Int?, picked: Set<String>, onTap: (Transaction) -> Unit, onHold: (Transaction) -> Unit,
) {
    val lines = foldQuiet(timelineHours(transactions))
    val untimed = transactions.filter { hourOf(it.time) == null }
    lines.forEachIndexed { n, line ->
        val firstLine = n == 0
        val lastLine = n == lines.lastIndex
        when (line) {
            // two or more empty hours: one break in the line, so a day busy at both ends stays short
            is RulerLine.Quiet -> item(key = "quiet-${line.latest}") {
                TimelineRow(joinsAbove = !firstLine, joinsBelow = !lastLine, broken = true, rail = {}) { RestBand("Quiet · ${line.label}") }
            }
            is RulerLine.Hour -> {
                val hour = line.hour
                val isNow = hour.hour == nowHour
                if (hour.items.isEmpty()) item(key = "hour-${hour.hour}") {
                    TimelineRow(joinsAbove = !firstLine, joinsBelow = !lastLine, rail = { HourLabel(hourLabel(hour.hour), isNow) }) { RestBand(null) }
                }
                else hour.items.forEachIndexed { i, t ->
                    item(key = t.id) {
                        TimelineRow(
                            joinsAbove = !(i == 0 && firstLine), joinsBelow = !(i == hour.items.lastIndex && lastLine), bowTo = typeInk(t.type),
                            rail = { clockLabel(t.time)?.let { TimeBadge(it) } },
                        ) { TimelineCard(t, picked, onTap, onHold) }
                    }
                }
            }
        }
    }
    if (untimed.isNotEmpty()) {
        item(key = "any-time") {
            Row(Modifier.fillMaxWidth().padding(start = RowStart + BowX - 6.dp, top = if (lines.isEmpty()) 4.dp else 16.dp, bottom = 4.dp).semantics { heading() }, verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Icon(Icons.Outlined.Schedule, null, Modifier.size(16.dp), tint = MaterialTheme.colorScheme.onSurfaceVariant)
                Text("Any time", style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
        untimed.forEachIndexed { i, t ->
            item(key = t.id) {
                TimelineRow(joinsAbove = i > 0, joinsBelow = i < untimed.lastIndex, bowTo = typeInk(t.type), rail = {}) { TimelineCard(t, picked, onTap, onHold) }
            }
        }
    }
}

/**
 * A line of the ruler: the rail on the left, with the line down it and [rail] (an hour, or a transaction's time) beside the line,
 * then what sits on the right. With [bowTo] the line bows out to a dot of that colour at the row's middle, a transaction's place on
 * it; [broken] zigzags it across a folded stretch of empty hours.
 */
@Composable
private fun TimelineRow(
    joinsAbove: Boolean, joinsBelow: Boolean, bowTo: Color? = null, broken: Boolean = false,
    rail: @Composable () -> Unit, content: @Composable RowScope.() -> Unit,
) {
    val line = lineColor()
    Row(Modifier.fillMaxWidth().height(IntrinsicSize.Min).padding(start = RowStart, end = 4.dp), verticalAlignment = Alignment.CenterVertically) {
        Box(
            Modifier.width(RailWidth).fillMaxHeight().drawBehind {
                val x0 = LineX.toPx()
                val x1 = BowX.toPx()
                val w = 2.dp.toPx()
                val h = size.height
                val mid = h / 2
                val path = Path().apply {
                    when {
                        bowTo != null -> {
                            // a smooth bow out to the dot and back, so the line seems to reach for the time beside it
                            moveTo(x0, if (joinsAbove) 0f else mid)
                            if (joinsAbove) cubicTo(x0, h * 0.28f, x1, h * 0.3f, x1, mid)
                            if (joinsBelow) { if (!joinsAbove) moveTo(x1, mid); cubicTo(x1, h * 0.7f, x0, h * 0.72f, x0, h) }
                        }
                        broken -> {
                            // straight in and out, a zigzag across the middle half: time that passed and is not drawn
                            val amp = 4.dp.toPx()
                            val step = 4.dp.toPx()
                            moveTo(x0, 0f); lineTo(x0, h * 0.25f)
                            var y = h * 0.25f
                            var side = 1f
                            while (y + step < h * 0.75f) { y += step; lineTo(x0 + side * amp, y); side = -side }
                            lineTo(x0, h * 0.75f); lineTo(x0, h)
                        }
                        else -> {
                            moveTo(x0, if (joinsAbove) 0f else mid)
                            lineTo(x0, if (joinsBelow) h else mid)
                        }
                    }
                }
                drawPath(path, line, style = Stroke(w))
                bowTo?.let { drawCircle(it, 4.5.dp.toPx(), Offset(x1, mid)) }
            },
            contentAlignment = Alignment.CenterStart,
        ) { Box(Modifier.padding(start = BowX + 7.dp)) { rail() } }
        content()
    }
}

/** An empty hour beside the line, quiet unless it is the hour now. */
@Composable
private fun HourLabel(label: String, isNow: Boolean) {
    Text(
        label, style = MaterialTheme.typography.labelSmall, maxLines = 1,
        fontWeight = if (isNow) FontWeight.SemiBold else FontWeight.Normal,
        color = if (isNow) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurfaceVariant,
    )
}

/** A transaction's time, in a small box beside its dot, on one line: the clock and its half of the day. The one place the time is shown. */
@Composable
private fun TimeBadge(clock: Pair<String, String>) {
    val shape = RoundedCornerShape(8.dp)
    Row(
        Modifier.clip(shape).background(glass())
            .border(1.dp, MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.7f), shape)
            .padding(horizontal = 5.dp, vertical = 4.dp),
    ) {
        // on one baseline, so the smaller half of the day sits level with the clock's foot
        Text(clock.first, Modifier.alignByBaseline(), style = MaterialTheme.typography.labelSmall, fontWeight = FontWeight.SemiBold, maxLines = 1, softWrap = false)
        Text(" " + clock.second, Modifier.alignByBaseline(), style = MaterialTheme.typography.labelSmall.copy(fontSize = 9.sp), color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 1, softWrap = false)
    }
}

/** Where nothing happened: a hatched rest band, with [label] on it for a folded stretch. */
@Composable
private fun RowScope.RestBand(label: String?) {
    Box(
        Modifier.weight(1f).padding(vertical = if (label == null) 8.dp else 10.dp).height(if (label == null) 10.dp else 28.dp)
            .clip(RoundedCornerShape(if (label == null) 5.dp else 8.dp)).hatch(hatchInk())
            .then(if (label != null) Modifier.semantics(mergeDescendants = true) { contentDescription = "Nothing, ${label.substringAfter("· ").replace("–", " to ")}" } else Modifier),
        contentAlignment = Alignment.CenterStart,
    ) {
        if (label != null) Text(
            label,
            Modifier.padding(start = 8.dp).clip(RoundedCornerShape(6.dp)).background(MaterialTheme.colorScheme.surface.copy(alpha = 0.92f)).padding(horizontal = 8.dp, vertical = 2.dp),
            style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }
}

/** A transaction's card on the timeline, washed in its type's colour; its time is on the ruler. A hold starts picking, as in the list. */
@Composable
private fun RowScope.TimelineCard(t: Transaction, picked: Set<String>, onTap: (Transaction) -> Unit, onHold: (Transaction) -> Unit) {
    val tint = typeInk(t.type)
    val dark = MaterialTheme.colorScheme.surface.luminance() < 0.5f
    val shape = RoundedCornerShape(18.dp)
    val isPicked = t.id in picked
    Row(
        Modifier.weight(1f).padding(vertical = 4.dp).clip(shape)
            .background(if (isPicked) MaterialTheme.colorScheme.secondaryContainer else tint.copy(alpha = if (dark) 0.14f else 0.1f))
            .border(BorderStroke(1.dp, tint.copy(alpha = 0.07f)), shape)
            .combinedClickable(onClickLabel = "Open", onLongClickLabel = "Select", onLongClick = { onHold(t) }) { onTap(t) }
            .padding(horizontal = 14.dp, vertical = 10.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        // while picking, every card shows whether it is ticked
        if (picked.isNotEmpty()) {
            if (isPicked) PickedBadge() else Icon(Icons.Outlined.RadioButtonUnchecked, "Not selected", Modifier.padding(4.dp), tint = MaterialTheme.colorScheme.outline)
        }
        QuietRow(t, amount = {
            // the currency under the figure, small and faint, so the name beside it has the room
            MoneyText(t.amount, t.currency, prefix = signPrefix(t), style = MaterialTheme.typography.bodyMedium, color = amountColor(t), currencyBelow = true)
        })
    }
}

/** The ruler's columns: where a row starts, the rail's width, where the line runs and where it bows out to. */
private val RowStart = 8.dp
private val RailWidth = 82.dp
private val LineX = 6.dp
private val BowX = 16.dp

/** The ruler's line, in the accent, as the reference's line is in its own. */
@Composable
private fun lineColor(): Color = MaterialTheme.colorScheme.primary.copy(alpha = 0.55f)

/** Each type's colour from the palette, as on the form's type pills: money in in the accent, a transfer in amber, money out in coral. */
@Composable
private fun typeInk(type: String): Color = when (type) {
    "income" -> MaterialTheme.colorScheme.primary
    "transfer" -> MaterialTheme.colorScheme.tertiary
    else -> MaterialTheme.colorScheme.error
}
