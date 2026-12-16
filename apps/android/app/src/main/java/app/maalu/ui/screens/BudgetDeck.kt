@file:OptIn(ExperimentalMaterial3Api::class, ExperimentalMaterial3ExpressiveApi::class, ExperimentalLayoutApi::class)

package app.maalu.ui.screens

import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.material3.LocalContentColor
import androidx.compose.ui.graphics.drawscope.clipRect
import androidx.compose.ui.graphics.lerp
import app.maalu.ui.components.underStageHeader
import androidx.compose.foundation.layout.heightIn
import app.maalu.ui.components.LocalStageTop
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.outlined.NorthEast
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.BlendMode
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.CompositingStrategy
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.unit.em
import androidx.compose.ui.unit.Dp
import androidx.compose.animation.core.animateDpAsState
import androidx.compose.ui.unit.sp
import androidx.compose.ui.zIndex
import app.maalu.data.TileShare
import app.maalu.data.goalCaption
import app.maalu.data.goalsSentence
import app.maalu.data.limitCaption
import app.maalu.data.limitTileShare
import app.maalu.ui.theme.OnLime
import app.maalu.ui.theme.LimeMid
import app.maalu.ui.theme.Sora
import app.maalu.ui.theme.InstrumentSerif
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.IntrinsicSize
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Delete
import androidx.compose.material.icons.outlined.Edit
import androidx.compose.material.icons.outlined.Settings
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ExperimentalMaterial3ExpressiveApi
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.luminance
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import app.maalu.data.Api
import app.maalu.data.ApiResult
import app.maalu.data.Budget
import app.maalu.data.BudgetLine
import app.maalu.data.Fact
import app.maalu.data.FactTone
import app.maalu.data.FixedLine
import app.maalu.data.Goal
import app.maalu.data.LineMove
import app.maalu.data.Span
import app.maalu.data.Transaction
import app.maalu.data.TxFilters
import app.maalu.data.allowed
import app.maalu.data.budgetByKind
import app.maalu.data.budgetDaysLeft
import app.maalu.data.budgetSentence
import app.maalu.data.budgetSettingsShort
import app.maalu.data.categoryTransactions
import app.maalu.data.fixedInPeriod
import app.maalu.data.fixedLine
import app.maalu.data.formatMoney
import app.maalu.data.goalFacts
import app.maalu.data.goalLine
import app.maalu.data.goalMonths
import app.maalu.data.goalSentence
import app.maalu.data.heroExact
import app.maalu.data.limitFacts
import app.maalu.data.limitLine
import app.maalu.data.limitSentence
import app.maalu.data.perDay
import app.maalu.data.runsText
import app.maalu.data.settingsText
import app.maalu.data.shortDate
import app.maalu.ui.components.DangerButton
import app.maalu.ui.components.Glow
import app.maalu.ui.components.GlowFamily
import app.maalu.ui.components.GlowShape
import app.maalu.ui.components.LocalStageGlow
import app.maalu.ui.components.PrimaryButton
import app.maalu.ui.components.SecondaryButton
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.launch
import java.math.BigDecimal
import java.math.RoundingMode
import java.time.LocalDate
import java.time.temporal.ChronoUnit

/** A part of the Budget deck: the whole budget, one monthly limit, one limit for set dates, or one savings goal. */
private sealed interface BudgetPart {
    data object Overview : BudgetPart
    data class Limit(val line: BudgetLine) : BudgetPart
    data class Fixed(val line: FixedLine) : BudgetPart
    data object Goals : BudgetPart
    data class Saving(val goal: Goal) : BudgetPart
}

/** What an opened limit or goal is called, for the Budget section's own page: "line:<id>" or "goal:<id>". */
internal fun lineKey(id: String) = "line:$id"
internal fun goalKey(id: String) = "goal:$id"

/** Where today falls in the current period: its day and how many there are, for an even pace through a limit. */
private class Pace(val day: Long, val days: Long) { val share: BigDecimal get() = BigDecimal(day).divide(BigDecimal(days), 4, RoundingMode.HALF_EVEN) }

private fun paceOf(b: Budget, today: LocalDate): Pace? = b.period?.takeIf { it.isCurrent }?.let { p ->
    val start = LocalDate.parse(p.start)
    Pace(ChronoUnit.DAYS.between(start, today) + 1, ChronoUnit.DAYS.between(start, LocalDate.parse(p.end)) + 1)
}

/** A limit's light: coral over, amber close, the accent on track. */
private fun statusGlow(status: String): Glow = when (status) {
    "over" -> Glow(GlowFamily.Coral, GlowShape.Full)
    "warning" -> Glow(GlowFamily.Amber, GlowShape.Rising)
    else -> Glow(GlowFamily.Lime, GlowShape.Rising)
}

/** A limit bar's fill up to the limit: the accent when it is over (the run past it is coral), else its status' colour. */
@Composable
private fun barFill(status: String): Color = if (status == "over") leadInk() else statusInk(status)

@Composable
private fun statusInk(status: String): Color = when (status) {
    "over" -> MaterialTheme.colorScheme.error
    "warning" -> MaterialTheme.colorScheme.tertiary
    else -> leadInk()
}

private fun dec(s: String?): BigDecimal = s?.toBigDecimalOrNull() ?: BigDecimal.ZERO

/**
 * Budget as a deck of parts, like Accounts: the whole budget first, with a row for each limit and goal that takes you to it, then one
 * monthly limit a part, the limits for set dates running in this period, and one savings goal a part. [startAt] is the part to open
 * on, the one just left.
 */
@Composable
internal fun BudgetDeck(b: Budget, goals: List<Goal>, startAt: String?, onOpen: (key: String, name: String) -> Unit, onSettings: () -> Unit, onFixed: (FixedLine) -> Unit) {
    val today = LocalDate.now()
    val parts = buildList {
        add(BudgetPart.Overview)
        b.lines.forEach { add(BudgetPart.Limit(it)) }
        fixedInPeriod(b).forEach { add(BudgetPart.Fixed(it)) }
        // the goals together, as a stack, before each of them
        if (goals.isNotEmpty()) add(BudgetPart.Goals)
        goals.forEach { add(BudgetPart.Saving(it)) }
    }
    fun keyOf(p: BudgetPart?): Any = when (p) {
        BudgetPart.Overview -> "overview"
        is BudgetPart.Limit -> lineKey(p.line.id)
        is BudgetPart.Fixed -> "fixed:${p.line.id}"
        BudgetPart.Goals -> "goals"
        is BudgetPart.Saving -> goalKey(p.goal.id)
        null -> "none"
    }
    val deck = rememberPagerState { parts.size }
    val scope = rememberCoroutineScope()
    // back from a limit or goal, the deck opens on it rather than at the start
    LaunchedEffect(Unit) { parts.indexOfFirst { keyOf(it) == startAt }.takeIf { it > 0 }?.let { deck.scrollToPage(it) } }
    val days = budgetDaysLeft(b, today)
    val end = b.period?.takeIf { it.isCurrent }?.end?.let(LocalDate::parse)
    fun perDayOf(available: String): BigDecimal? = end?.let { e -> dec(available).takeIf { it.signum() > 0 }?.let { perDay(it, today, e) } }
    val pace = paceOf(b, today)
    val glowOf: (Int) -> Glow? = { i ->
        when (val p = parts.getOrNull(i)) {
            BudgetPart.Overview -> if (b.lines.isEmpty()) Glow(GlowFamily.Lime, GlowShape.Quiet) else statusGlow(b.totals.status)
            is BudgetPart.Limit -> statusGlow(p.line.status)
            is BudgetPart.Fixed -> statusGlow(p.line.status)
            BudgetPart.Goals, is BudgetPart.Saving -> Glow(GlowFamily.Lime, GlowShape.Rising)
            null -> Glow(GlowFamily.Lime, GlowShape.Quiet)
        }
    }
    PartDeck(parts.size, glowOf, deck = deck, key = { keyOf(parts.getOrNull(it)) }) { i ->
        when (val p = parts[i]) {
            BudgetPart.Overview -> OverviewPart(b, today, onSettings, onOpen, onFixed)
            BudgetPart.Goals -> GoalsPart(goals, onOpen)
            is BudgetPart.Limit -> LimitPart(p.line, b.currency, days, perDayOf(p.line.available), pace) { onOpen(lineKey(p.line.id), p.line.name) }
            is BudgetPart.Fixed -> FixedPart(p.line, b.currency) { onFixed(p.line) }
            is BudgetPart.Saving -> GoalPart(p.goal) { onOpen(goalKey(p.goal.id), p.goal.name) }
        }
    }
}

/**
 * The whole budget: the settings above, the sentence (which carries the exact figure), and a stack of tiles, one for each monthly
 * limit and each limit for set dates running in the period; a tile opens its limit.
 */
@Composable
private fun OverviewPart(b: Budget, today: LocalDate, onSettings: () -> Unit, onOpen: (key: String, name: String) -> Unit, onFixed: (FixedLine) -> Unit) {
    val running = fixedInPeriod(b)
    StackFrame("Budget", budgetSentence(b, today), above = { SettingsPill(budgetSettingsShort(b), onSettings) }) {
        b.lines.forEachIndexed { i, l ->
            val share = limitTileShare(dec(l.activity), l.allowed())
            StackTile(i, "${l.percent}%", l.name, limitCaption(l.available, b.currency), tileLook(l.status), share) { onOpen(lineKey(l.id), l.name) }
        }
        running.forEachIndexed { i, f ->
            val share = limitTileShare(dec(f.activity), dec(f.amount))
            StackTile(b.lines.size + i, "${f.percent}%", f.name, limitCaption(f.available, b.currency), tileLook(f.status), share) { onFixed(f) }
        }
    }
}

/** The goals together: what they hold of what they aim for, and a stack of tiles in the accent's family; a tile opens its goal. */
@Composable
private fun GoalsPart(goals: List<Goal>, onOpen: (key: String, name: String) -> Unit) {
    StackFrame("Goals", goalsSentence(goals), above = null) {
        goals.forEachIndexed { i, g ->
            StackTile(i, "${g.percent}%", g.name, goalCaption(g), tileLook("goal"), TileShare((g.percent / 100f).coerceIn(0f, 1f), over = false)) { onOpen(goalKey(g.id), g.name) }
        }
    }
}

/**
 * A part whose figures are a stack of tiles: the sentence at the top and the stack at the foot of the stage, scrolling when it is
 * taller than the room between them.
 */
@Composable
private fun StackFrame(title: String, sentence: String, above: (@Composable () -> Unit)?, tiles: @Composable ColumnScope.() -> Unit) {
    // the whole part scrolls, up under the header to the stage's own edge; when it fits, the stack sits at the foot of the stage
    BoxWithConstraints(Modifier.fillMaxSize()) {
        val room = maxHeight
        // fading out just before it goes under the header, as the lists do
        val scroll = rememberScrollState()
        Column(Modifier.fillMaxSize().underStageHeader(scroll.value > 0).verticalScroll(scroll)) {
            Column(Modifier.heightIn(min = room).padding(top = LocalStageTop.current + 6.dp), verticalArrangement = Arrangement.SpaceBetween) {
                Column(Modifier.padding(start = 26.dp, end = 22.dp).fillMaxWidth(0.9f), verticalArrangement = Arrangement.spacedBy(16.dp)) {
                    PartTitle(title)
                    above?.invoke()
                    Sentence(sentence)
                }
                // each tile lies over the foot of the one before it; the space under the last is inside the scroll, so its shadow
                // is not cut off
                Column(
                    Modifier.fillMaxWidth().padding(start = 26.dp, end = 22.dp, top = 32.dp, bottom = 24.dp),
                    verticalArrangement = Arrangement.spacedBy((-22).dp), content = tiles,
                )
            }
        }
    }
}

/** A tile's colours: its block, the ink on it, and its stripes (faint, as the mocks have them). */
/** A tile's colours: the full colour that fills it for what is used, its half tone (the rest), and its ink. */
private class TileLook(val fill: Color, val half: Color, val ink: Color)

/**
 * A tile's colours by status: coral over, amber close, the accent on track and for goals. The half tone is the colour at half strength
 * over white, so it stays light, and the ink reads on it, on the dark stage too.
 */
@Composable
private fun tileLook(status: String): TileLook {
    val coral = GlowFamily.Coral; val amber = GlowFamily.Amber; val lime = GlowFamily.Lime
    // pure lime vanishes into the lime light of the light stage: there a tile takes lime's in-between step, still under dark ink
    val green = if (MaterialTheme.colorScheme.surface.luminance() < 0.5f) lime.main else LimeMid
    return when (status) {
        "over" -> TileLook(coral.main, lerp(coral.main, Color.White, 0.5f), coral.night)
        "warning" -> TileLook(amber.main, lerp(amber.main, Color.White, 0.5f), amber.night)
        else -> TileLook(green, lerp(green, Color.White, 0.5f), OnLime)
    }
}

/** An overrun on a limit's bar, as [overrun] draws one: a faint coral wash and fainter deeper-coral stripes. */
private val OverWash = GlowFamily.Coral.main.copy(alpha = 0.14f)
private val OverHatch = GlowFamily.Coral.deep.copy(alpha = 0.32f)

/** The stripes on what was spent past a limit: the palette's coral ink, clear on the coral fill. */
private val OverStripe = GlowFamily.Coral.dim.copy(alpha = 0.6f)
// the serif of the big figures elsewhere, a little larger than Sora was, as its figures run narrower
private val TileFigure = TextStyle(fontFamily = InstrumentSerif, fontWeight = FontWeight.Normal, fontSize = 54.sp, lineHeight = 54.sp, letterSpacing = (-0.03).em)

/**
 * One tile of a stack, which is its own progress: the half tone, filled in full colour from the left for what was used. Past a limit
 * the whole tile is filled and the overrun, from where the limit ends, is striped red, the stripes fading out before the frosted ↗.
 * The big figure is the percent, the caption the name and what is left or over. A tap opens it.
 */
@Composable
private fun StackTile(index: Int, figure: String, name: String, caption: String, look: TileLook, share: TileShare, onClick: () -> Unit) {
    val shape = RoundedCornerShape(30.dp)
    // the shadow that lifts each tile off the one under it: deep on the dark stage, light on the white one
    val dark = MaterialTheme.colorScheme.surface.luminance() < 0.5f
    val shade = if (dark) Color.Black else Color.Black.copy(alpha = 0.35f)
    Surface(
        onClick = onClick, shape = shape, color = look.half, contentColor = look.ink,
        modifier = Modifier.zIndex(index.toFloat()).fillMaxWidth().height(112.dp).shadow(if (dark) 18.dp else 8.dp, shape, ambientColor = shade, spotColor = shade),
    ) {
        BoxWithConstraints(Modifier.fillMaxSize()) {
            val to = maxWidth * share.solid
            if (share.over) {
                Box(Modifier.fillMaxSize().background(look.fill))
                Box(Modifier.align(Alignment.CenterEnd).fillMaxHeight().width(maxWidth - to).fadingStripes(OverStripe, width = 2.dp, step = 7.dp))
            }
            else Box(Modifier.fillMaxHeight().width(to).background(look.fill))
            // centred in what shows: the next tile lies over this one's last 22dp
            Row(Modifier.fillMaxSize().padding(start = 22.dp, end = 18.dp, top = 4.dp, bottom = 22.dp), verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                    // the % a size down, so the number leads
                    Text(
                        if (figure.endsWith("%")) buildAnnotatedString { append(figure.dropLast(1)); withStyle(SpanStyle(fontSize = 0.6.em)) { append("%") } } else AnnotatedString(figure),
                        style = TileFigure, maxLines = 1,
                    )
                    // one line: what is left or over is laid out first and always shown whole, and a long name gives way to it in "…"
                    val style = MaterialTheme.typography.labelSmall.copy(fontWeight = FontWeight.SemiBold, letterSpacing = 0.07.em, color = LocalContentColor.current.copy(alpha = 0.75f))
                    Row {
                        Text(name.uppercase(), Modifier.weight(1f, fill = false), style = style, maxLines = 1, overflow = TextOverflow.Ellipsis)
                        Text(" · ${caption.uppercase()}", style = style, maxLines = 1, softWrap = false)
                    }
                }
                // frosted: a light veil and a faint light edge, on the tile's own colour since the stripes have faded out under it
                Box(
                    Modifier.size(44.dp).clip(CircleShape).background(Color.White.copy(alpha = 0.26f)).border(1.dp, Color.White.copy(alpha = 0.42f), CircleShape),
                    contentAlignment = Alignment.Center,
                ) { Icon(Icons.Outlined.NorthEast, null, Modifier.size(20.dp)) }
            }
        }
    }
}

/** Diagonal stripes, [width] thick every [step], that fade out toward the right edge (from 92dp before it to 56dp), so the ↗ stands on plain colour. */
private fun Modifier.fadingStripes(ink: Color, width: Dp, step: Dp) = graphicsLayer { compositingStrategy = CompositingStrategy.Offscreen }.drawWithContent {
    val step = step.toPx()
    val width = width.toPx()
    var x = -size.height
    while (x < size.width) {
        drawLine(ink, Offset(x, size.height), Offset(x + size.height, 0f), strokeWidth = width)
        x += step
    }
    drawRect(Brush.horizontalGradient(listOf(Color.Black, Color.Transparent), startX = size.width - 92.dp.toPx(), endX = size.width - 56.dp.toPx()), blendMode = BlendMode.DstIn)
}

/** The budget's settings in a word, as a quiet pill that opens them. */
@Composable
private fun SettingsPill(text: String, onClick: () -> Unit) {
    val dark = MaterialTheme.colorScheme.surface.luminance() < 0.5f
    Surface(
        onClick = onClick, shape = RoundedCornerShape(16.dp),
        color = if (dark) Color.Black.copy(alpha = 0.2f) else Color.White.copy(alpha = 0.62f),
        border = BorderStroke(1.dp, if (dark) Color.White.copy(alpha = 0.08f) else Color.Black.copy(alpha = 0.06f)),
    ) {
        Row(Modifier.padding(horizontal = 12.dp, vertical = 7.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Icon(Icons.Outlined.Settings, null, Modifier.size(16.dp), tint = MaterialTheme.colorScheme.onSurfaceVariant)
            Text(text, style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 1, overflow = TextOverflow.Ellipsis)
        }
    }
}

/** The line above a limit or goal: a round mark with its initial, and what it is. */
@Composable
private fun ItemLine(line: String) {
    if (line.isNotEmpty()) Text(line, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 1, overflow = TextOverflow.Ellipsis)
}

/** One monthly limit: what it counts, where it stands, spent against it with an even pace marked, a few facts, Open, and what is left. */
@Composable
private fun LimitPart(l: BudgetLine, currency: String, days: Long?, perDayLeft: BigDecimal?, pace: Pace?, onOpen: () -> Unit) {
    PartFrame(
        "Monthly limit",
        limitSentence(l.name, l.available, l.status, currency, days, perDayLeft),
        "left this period, $currency", heroExact(dec(l.available)),
        above = { ItemLine(limitLine(l)) },
    ) {
        Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(20.dp)) {
            LimitBar(dec(l.activity), l.allowed(), barFill(l.status), currency, pace)
            FactsRow(limitFacts(l.available, l.percent, l.status, l.movedIn, currency, days, perDayLeft))
            PartPill("Open ${l.name}", onOpen)
        }
    }
}

/** A limit for set dates: one total over its whole stretch; Open shows its sheet. */
@Composable
private fun FixedPart(f: FixedLine, currency: String, onOpen: () -> Unit) {
    val days = f.daysLeft?.toLong()?.takeIf { f.state == "active" }
    PartFrame(
        "Limit for set dates",
        limitSentence(f.name, f.available, f.status, currency, days, null),
        "left of it, $currency", heroExact(dec(f.available)),
        above = { ItemLine(fixedLine(f)) },
    ) {
        Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(20.dp)) {
            LimitBar(dec(f.activity), dec(f.amount), barFill(f.status), currency, null)
            FactsRow(limitFacts(f.available, f.percent, f.status, "0", currency, days, null))
            PartPill("Open ${f.name}", onOpen)
        }
    }
}

/** A savings goal: what it follows, what it needs, how far along it is, a few facts, Open, and what is saved. */
@Composable
private fun GoalPart(g: Goal, onOpen: () -> Unit) {
    PartFrame("Goal", goalSentence(g), "saved, ${g.currency}", heroExact(dec(g.saved)), above = { ItemLine(goalLine(g)) }) {
        Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(20.dp)) {
            GoalBar(g.percent)
            FactsRow(goalFacts(g))
            PartPill("Open ${g.name}", onOpen)
        }
    }
}

/**
 * Spent against a limit on one scale: up to the limit in its status' colour, past it in coral with the limit marked, and a dashed line
 * where an even pace through the period would be today.
 */
@Composable
private fun LimitBar(spent: BigDecimal, limit: BigDecimal, fill: Color, currency: String, pace: Pace?) {
    val s = spent.max(BigDecimal.ZERO)
    val lim = limit.max(BigDecimal.ZERO)
    val most = s.max(lim).takeIf { it.signum() > 0 } ?: BigDecimal.ONE
    fun of(v: BigDecimal) = v.divide(most, 4, RoundingMode.HALF_EVEN).toFloat()
    val within = of(s.min(lim))
    val over = of((s - lim).max(BigDecimal.ZERO))
    val paceAmount = pace?.let { lim.multiply(it.share).setScale(2, RoundingMode.HALF_EVEN) }
    val mark = MaterialTheme.colorScheme.onSurface
    // dark ink on a light fill (lime, amber), white on a dark one (the ink a light stage fills with)
    val onFill = if (fill.luminance() > 0.4f) OnLime else Color.White
    Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
        Row {
            Text("Spent ${formatMoney(s.toPlainString(), currency)}", Modifier.weight(1f), style = MaterialTheme.typography.bodyLarge)
            Text("of ${formatMoney(lim.toPlainString(), currency)}", style = MaterialTheme.typography.bodyLarge, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        Box(
            // hatched where the spending has not reached; over the limit the bar fills the track, so its overrun is not hatched twice
            Modifier.fillMaxWidth().height(44.dp).clip(RoundedCornerShape(14.dp)).then(if (s > lim) Modifier else Modifier.hatch(hatchInk()))
                .semantics { contentDescription = "${formatMoney(s.toPlainString(), currency)} spent of ${formatMoney(lim.toPlainString(), currency)}" },
        ) {
            Canvas(Modifier.fillMaxSize()) {
                drawRect(fill, size = size.copy(width = size.width * within))
                // past the limit, the faint coral wash striped in deeper coral that every overrun takes, not a slab of red
                if (over > 0f) clipRect(left = size.width * within) {
                    drawRect(OverWash, topLeft = Offset(size.width * within, 0f), size = size.copy(width = size.width * over))
                    val step = 7.dp.toPx()
                    var x = size.width * within - size.height
                    while (x < size.width) {
                        drawLine(OverHatch, Offset(x, size.height), Offset(x + size.height, 0f), strokeWidth = 2.dp.toPx())
                        x += step
                    }
                }
                paceAmount?.let { p ->
                    val x = size.width * of(p)
                    // over the fill the mark takes the fill's own ink, as the page's ink (white in dark) vanished on lime; past it, the page's
                    val ink = if (x <= size.width * within) onFill else mark
                    drawLine(ink, Offset(x, 0f), Offset(x, size.height), strokeWidth = 2.dp.toPx(), pathEffect = PathEffect.dashPathEffect(floatArrayOf(6.dp.toPx(), 4.dp.toPx())))
                }
            }
        }
        if (pace != null && paceAmount != null) Text(
            "An even pace would be ${formatMoney(paceAmount.toPlainString(), currency)} by today, day ${pace.day} of ${pace.days}.",
            style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }
}

/** How far a goal is along, as a thick bar on a hatched track. */
@Composable
private fun GoalBar(percent: Int) {
    Box(Modifier.fillMaxWidth().height(44.dp).clip(RoundedCornerShape(14.dp)).hatch(hatchInk())) {
        Box(Modifier.fillMaxWidth((percent / 100f).coerceIn(0.02f, 1f)).fillMaxHeight().background(leadInk()))
    }
}

/** What a limit counted this period: the latest few of its categories' transactions, and how many there were. */
private class LimitTransactions(val latest: List<Transaction>, val count: Int)

/**
 * A monthly limit opened: one calm page that scrolls under its light, dimmed. Where it stands with the even pace, what it counted
 * this period (each category opens in Transactions), the money moved in or out with Undo, and its details with every action.
 */
@Composable
internal fun LimitPage(
    api: Api, b: Budget, l: BudgetLine, moves: List<LineMove>,
    onMove: () -> Unit, onHistory: () -> Unit, onUndo: (String) -> Unit, onEdit: () -> Unit, onDelete: () -> Unit,
    onChanged: () -> Unit, onShowTransactions: (TxFilters) -> Unit,
    /** The screen's refresh count: a pull reloads the preview even when the budget comes back the same. */
    refresh: Int = 0,
) {
    val today = LocalDate.now()
    val report = LocalStageGlow.current
    LaunchedEffect(l.status) { report(Glow(statusGlow(l.status).family, GlowShape.Quiet)) }
    val span = b.period?.let { Span(LocalDate.parse(it.start), LocalDate.parse(it.end)) }
    var reload by remember { mutableIntStateOf(0) }
    var counted by remember(l.id) { mutableStateOf<LimitTransactions?>(null) }
    var failed by remember(l.id) { mutableStateOf(false) }
    // the transactions API takes one category at a time, so each is asked for and the newest of them kept
    LaunchedEffect(l.id, b, reload, refresh) {
        if (span == null) return@LaunchedEffect
        val answers = coroutineScope {
            l.categories.map { c ->
                // every one in the period, not a page: a parent and its child both match a transaction, so the count is of distinct ones
                async { api.get<List<Transaction>>("transactions", mapOf("category_id" to c.id, "date_from" to "${span.from}", "date_to" to "${span.to}")) }
            }.awaitAll()
        }
        if (answers.any { it is ApiResult.Failed }) { failed = true; return@LaunchedEffect }
        val oks = answers.mapNotNull { r -> if (r is ApiResult.Ok) r else null }
        failed = false
        val all = oks.flatMap { it.data }.distinctBy { it.id }
        counted = LimitTransactions(all.sortedWith(compareByDescending<Transaction> { it.date }.thenByDescending { it.time ?: "" }).take(5), all.size)
    }
    var selected by remember { mutableStateOf<Transaction?>(null) }
    val scope = rememberCoroutineScope()
    val days = budgetDaysLeft(b, today)
    val end = b.period?.takeIf { it.isCurrent }?.end?.let(LocalDate::parse)
    val perDayLeft = end?.let { e -> dec(l.available).takeIf { it.signum() > 0 }?.let { perDay(it, today, e) } }

    val list = rememberLazyListState()
    LazyColumn(Modifier.fillMaxSize().underStageHeader(list.canScrollBackward), state = list, contentPadding = PaddingValues(start = 26.dp, end = 22.dp, top = LocalStageTop.current + 6.dp, bottom = 40.dp)) {
        item("head") {
            Column(Modifier.fillMaxWidth().padding(top = 6.dp), verticalArrangement = Arrangement.spacedBy(18.dp)) {
                PartTitle("Monthly limit")
                ItemLine(limitLine(l))
                PartHero("left this period, ${b.currency}", heroExact(dec(l.available)))
                Box(Modifier.fillMaxWidth(0.94f)) { Sentence(limitSentence(l.name, l.available, l.status, b.currency, days, perDayLeft)) }
                LimitBar(dec(l.activity), l.allowed(), barFill(l.status), b.currency, paceOf(b, today))
            }
        }
        item("counted") {
            val c = counted
            PageSection(
                when {
                    failed -> "Couldn't load what [${l.name}] counted this period."
                    c == null -> "Loading what [${l.name}] counted this period…"
                    c.count == 0 -> "Nothing has come out of [${l.name}] this period."
                    else -> "[${c.count} ${if (c.count == 1) "transaction" else "transactions"}] came out of [${l.name}] this period."
                },
            ) {
                if (failed) TextButton(onClick = { reload++ }, shapes = ButtonDefaults.shapes()) { Text("Try again") }
                c?.latest?.forEach { t ->
                    Surface(onClick = { selected = t }, shape = RoundedCornerShape(20.dp), color = frost(), border = frostBorder()) {
                        Row(Modifier.fillMaxWidth().padding(horizontal = 14.dp, vertical = 12.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                            QuietRow(t, below = shortDate(t.date))
                        }
                    }
                }
                // each category it counts opens in Transactions for this period
                if (span != null && l.categories.isNotEmpty()) FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    l.categories.forEach { cat -> PartPill(if (l.categories.size == 1) "All of them in Transactions" else "${cat.name} in Transactions") { onShowTransactions(categoryTransactions(cat.id, cat.name, span)) } }
                }
            }
        }
        item("moves") {
            PageSection(if (moves.isEmpty()) "Nothing was moved in or out of [${l.name}] this period." else "[${moves.size} ${if (moves.size == 1) "move" else "moves"}] touched [${l.name}] this period.") {
                moves.forEach { m ->
                    Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(20.dp)).background(frost()).border(frostBorder(), RoundedCornerShape(20.dp)).padding(start = 16.dp, end = 4.dp, top = 6.dp, bottom = 6.dp), verticalAlignment = Alignment.CenterVertically) {
                        Column(Modifier.weight(1f)) {
                            Text(m.text, style = MaterialTheme.typography.bodyMedium)
                            m.note?.takeIf { it.isNotBlank() }?.let { Text(it, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant) }
                        }
                        TextButton(onClick = { onUndo(m.id) }, shapes = ButtonDefaults.shapes()) { Text("Undo") }
                    }
                }
                FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    PartPill("Move money in", onMove)
                    PartPill("History", onHistory)
                }
            }
        }
        item("details") {
            PageSection("Everything about [${l.name}], and what you can do with it.") {
                DetailRows(
                    listOfNotNull(
                        "Limit" to "${formatMoney(l.amount, b.currency)} a month",
                        when (l.kind) { "need" -> "Kind" to "Need"; "want" -> "Kind" to "Want"; else -> null },
                        "Rolls over" to if (l.rollover) "Yes" else "No",
                        dec(l.carried).takeIf { it.signum() != 0 }?.let { "Carried in" to formatMoney(it.toPlainString(), b.currency) },
                        dec(l.movedIn).takeIf { it.signum() != 0 }?.let { "Moved in" to formatMoney(it.toPlainString(), b.currency) },
                        dec(l.movedOut).takeIf { it.signum() != 0 }?.let { "Moved out" to formatMoney(it.toPlainString(), b.currency) },
                        l.categories.takeIf { it.isNotEmpty() }?.let { "Counts" to it.joinToString(", ") { c -> c.name } },
                        runsText(l)?.let { "Runs" to it.removePrefix("Runs ") },
                    ),
                )
                FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    PrimaryButton(onClick = onMove) { Text("Move money in") }
                    SecondaryButton(onClick = onEdit) { Icon(Icons.Outlined.Edit, null, Modifier.padding(end = 6.dp)); Text("Edit") }
                    DangerButton(onClick = onDelete) { Icon(Icons.Outlined.Delete, null, Modifier.padding(end = 6.dp)); Text("Delete") }
                }
            }
        }
    }
    selected?.let { t -> TransactionDetailHost(api, t, scope, onClose = { selected = null }, onChanged = { onChanged(); reload++ }) }
}

/**
 * A savings goal opened: what is saved and how far along, the months still to go at what each needs, where the money is kept, and its
 * details with every action. A goal that follows an account takes its balance; any other has money added or taken out by hand.
 */
@Composable
internal fun GoalPage(g: Goal, onMoney: () -> Unit, onEdit: () -> Unit, onDelete: () -> Unit) {
    val report = LocalStageGlow.current
    LaunchedEffect(Unit) { report(Glow(GlowFamily.Lime, GlowShape.Quiet)) }
    val months = goalMonths(g, LocalDate.now())
    val list = rememberLazyListState()
    LazyColumn(Modifier.fillMaxSize().underStageHeader(list.canScrollBackward), state = list, contentPadding = PaddingValues(start = 26.dp, end = 22.dp, top = LocalStageTop.current + 6.dp, bottom = 40.dp)) {
        item("head") {
            Column(Modifier.fillMaxWidth().padding(top = 6.dp), verticalArrangement = Arrangement.spacedBy(18.dp)) {
                PartTitle("Goal")
                ItemLine(goalLine(g))
                PartHero("saved, ${g.currency}", heroExact(dec(g.saved)))
                Box(Modifier.fillMaxWidth(0.94f)) { Sentence(goalSentence(g)) }
                Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    Row {
                        Text("${formatMoney(g.saved, g.currency)} of ${formatMoney(g.targetAmount, g.currency)}", Modifier.weight(1f), style = MaterialTheme.typography.bodyLarge)
                        Text("${g.percent}%", style = MaterialTheme.typography.bodyLarge, fontWeight = FontWeight.SemiBold, color = MaterialTheme.colorScheme.primary)
                    }
                    GoalBar(g.percent)
                }
            }
        }
        val needed = dec(g.neededPerMonth)
        val period = if (g.periodStatus != null && g.periodPlanned != null) "This period: ${formatMoney(g.periodContributed ?: "0", g.currency)} of ${formatMoney(g.periodPlanned, g.currency)} set aside" +
            (if (g.periodStatus == "funded") ", which is all of it." else ".") else null
        if (!g.reached && months.isNotEmpty() && needed.signum() > 0) item("plan") {
            PageSection("The next [${months.size} ${if (months.size == 1) "month" else "months"}], at [${formatMoney(needed.toPlainString(), g.currency)}] each.") {
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    months.forEach { m ->
                        Column(Modifier.weight(1f), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            Box(Modifier.fillMaxWidth().height(56.dp).clip(RoundedCornerShape(12.dp)).hatch(hatchInk()))
                            Text(m, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    }
                }
                period?.let { Text(it, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant) }
            }
        }
        // a monthly plan with no date has no months to show, but what this period has had still counts
        else if (!g.reached && period != null) item("period") { PageSection(period) {} }
        item("kept") {
            val account = g.account
            PageSection(if (account != null) "It follows [${account.name}], so what that account holds is what's saved." else "You add money to it by hand, or take some out.") {
                if (account == null) PartPill("Add or take out money", onMoney)
            }
        }
        item("details") {
            PageSection("Everything about [${g.name}], and what you can do with it.") {
                DetailRows(
                    listOfNotNull(
                        "Target" to formatMoney(g.targetAmount, g.currency),
                        g.targetDate?.let { "By" to "${shortDate(it)} ${LocalDate.parse(it).year}" },
                        g.monthlyAmount?.let { "Plan" to "${formatMoney(it, g.currency)} a month" },
                        "Saved" to formatMoney(g.saved, g.currency),
                        g.account?.let { "Follows" to it.name },
                    ),
                )
                FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    if (g.account == null) PrimaryButton(onClick = onMoney) { Text("Add or take out money") }
                    if (g.account == null) SecondaryButton(onClick = onEdit) { Icon(Icons.Outlined.Edit, null, Modifier.padding(end = 6.dp)); Text("Edit") }
                    else PrimaryButton(onClick = onEdit) { Icon(Icons.Outlined.Edit, null, Modifier.padding(end = 6.dp)); Text("Edit") }
                    DangerButton(onClick = onDelete) { Icon(Icons.Outlined.Delete, null, Modifier.padding(end = 6.dp)); Text("Delete") }
                }
            }
        }
    }
}

/** Label and value rows on a see-through panel, as an account's details are. */
@Composable
private fun DetailRows(rows: List<Pair<String, String>>) {
    Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(20.dp)).background(frost()).border(frostBorder(), RoundedCornerShape(20.dp)).padding(horizontal = 18.dp, vertical = 6.dp)) {
        rows.forEach { (label, value) -> DetailRow(label, value) }
    }
}
