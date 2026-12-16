@file:OptIn(ExperimentalLayoutApi::class, ExperimentalMaterial3Api::class, ExperimentalMaterial3ExpressiveApi::class)

package app.maalu.ui.screens

import app.maalu.ui.components.underStageHeader
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.foundation.lazy.LazyListState
import app.maalu.data.rowsThatFit
import androidx.compose.ui.draw.clipToBounds
import app.maalu.data.sentenceRuns
import app.maalu.data.MarkKind
import app.maalu.ui.theme.InstrumentSerif
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.foundation.layout.heightIn
import app.maalu.ui.components.LocalStageTop
import androidx.compose.animation.core.animateDpAsState
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.gestures.snapping.SnapPosition
import androidx.compose.foundation.gestures.snapping.rememberSnapFlingBehavior
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.pager.VerticalPager
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ExperimentalMaterial3ExpressiveApi
import androidx.compose.material3.LocalContentColor
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.derivedStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.snapshotFlow
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.graphics.luminance
import androidx.compose.ui.zIndex
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.foundation.text.TextAutoSize
import androidx.compose.ui.unit.em
import androidx.compose.ui.unit.sp
import app.maalu.data.Account
import app.maalu.data.AvailableToSpend
import app.maalu.data.Budget
import app.maalu.data.CreditUsage
import app.maalu.data.DashboardSection
import app.maalu.data.Goal
import app.maalu.data.Kind
import app.maalu.data.KindShare
import app.maalu.data.creditUsage
import app.maalu.data.MonthlyPoint
import app.maalu.data.SpendingRow
import app.maalu.data.SpendingStack
import app.maalu.data.Transaction
import app.maalu.data.daysLeft
import app.maalu.data.dueWhen
import app.maalu.data.formatMoney
import app.maalu.data.heroNumber
import app.maalu.data.kept
import app.maalu.data.incomeRule
import app.maalu.data.kindShares
import app.maalu.data.monthShort
import app.maalu.data.netRows
import app.maalu.data.perDay
import app.maalu.data.shareOf
import app.maalu.data.shortDate
import app.maalu.data.spendingRows
import app.maalu.data.spendingStack
import app.maalu.data.title
import app.maalu.data.whenWas
import app.maalu.ui.components.Glow
import app.maalu.ui.components.GlowFamily
import app.maalu.ui.components.GlowShape
import app.maalu.ui.components.LocalStageGlow
import app.maalu.ui.theme.Lime
import app.maalu.ui.theme.OnLime
import app.maalu.ui.theme.Sora
import kotlinx.coroutines.flow.drop
import kotlinx.coroutines.launch
import java.math.BigDecimal
import java.math.RoundingMode
import java.time.LocalDate
import java.time.format.TextStyle as DateStyle
import java.util.Locale
import kotlin.math.abs

// Home as a deck of parts (the mock's "Home · parts that fade"): each part takes the whole stage, with a sentence, one visual and a big
// figure on its own gradient, and a swipe up or down fades it into the next. The cards with no part wait on a calm last page.

/** One part of the deck, and the dashboard section whose place and switch in "Arrange the dashboard" it follows. */
private enum class DeckPart(val section: DashboardSection) {
    Available(DashboardSection.Available),
    Kept(DashboardSection.Metrics),
    Spent(DashboardSection.Spending),
    Budget(DashboardSection.Budget),
    Goals(DashboardSection.Budget),
    Months(DashboardSection.Monthly),
    Trend(DashboardSection.SpendingTrend),
    Needs(DashboardSection.NeedsWants),
    Credit(DashboardSection.Credit),
    Upcoming(DashboardSection.Upcoming),
    Latest(DashboardSection.Latest),
}

/**
 * Home's deck. [sections] is what "Arrange the dashboard" shows, in its order; [rest] draws the last page, given the sections the parts
 * already said, so it shows only the others. Holding a part or the dots calls [onArrange]. Each part tells the stage its gradient as it
 * comes on screen.
 */
@Composable
internal fun HomeDeck(
    data: DashboardData,
    greeting: String?,
    sections: List<DashboardSection>,
    onOpenPlan: () -> Unit,
    onOpen: (Transaction) -> Unit,
    onSeeAll: () -> Unit,
    onArrange: () -> Unit,
    dayNote: suspend (LocalDate) -> String?,
    // counts Home's reloads, so the day note asks again after an edit even when the totals come back the same
    refresh: Int,
    rest: @Composable (covered: Set<DashboardSection>) -> Unit,
) {
    val today = LocalDate.now()
    val currency = data.available?.currency ?: data.figures?.totals?.currency ?: data.budget?.currency ?: ""
    val available = data.available?.takeIf { data.isCurrent }
    val figures = data.figures
    val budget = data.budget
    val upcoming = data.upcoming.orEmpty()
    val shares = figures?.let { kindShares(it.categories) }
    val credit = data.accounts.mapNotNull { a -> creditUsage(a.balance, a.creditLimit)?.let { a to it } }.sortedByDescending { it.second.percent }
    val latest = data.latest.orEmpty()
    // the top category and the rest, from the first month with any spending
    val trend = data.categoryMonths?.let { spendingStack(it, 6, top = 1) }?.let { st -> st.copy(months = st.months.dropWhile { it.total.signum() == 0 }) }
    val parts = sections.flatMap { s -> DeckPart.entries.filter { it.section == s } }.filter { part ->
        when (part) {
            DeckPart.Available -> available != null
            DeckPart.Kept -> figures != null
            DeckPart.Spent -> figures != null && spendingRows(figures.categories).isNotEmpty()
            DeckPart.Budget -> budget != null && budget.lines.isNotEmpty()
            DeckPart.Goals -> data.goals.isNotEmpty()
            DeckPart.Months -> data.monthly.size >= 2
            DeckPart.Trend -> trend != null && trend.months.size >= 2
            DeckPart.Needs -> shares != null
            DeckPart.Credit -> credit.isNotEmpty()
            DeckPart.Upcoming -> upcoming.any { it.type == "expense" }
            DeckPart.Latest -> latest.isNotEmpty()
        }
    }
    val covered = parts.map { it.section }.toSet()
    val pages = parts.size + 1
    // the part whose fuller report is open in a sheet: the working behind Available, or the card a part sums up
    var sheet by remember { mutableStateOf<DeckPart?>(null) }

    // the stage takes the gradient of the part on screen, worked out from the data shown, so a refresh that changes it changes the light
    val glowOf: (Int) -> Glow? = { page -> when (parts.getOrNull(page)) {
        DeckPart.Available -> if (available?.available?.startsWith("-") == true) Glow(GlowFamily.Coral, GlowShape.Full) else Glow(GlowFamily.Lime, GlowShape.Rising)
        DeckPart.Kept -> if (figures != null && kept(figures.totals.income, figures.totals.expense).startsWith("-")) Glow(GlowFamily.Coral, GlowShape.Rising) else Glow(GlowFamily.Lime, GlowShape.Rising)
        DeckPart.Spent, DeckPart.Trend -> Glow(GlowFamily.Amber, GlowShape.Rising)
        DeckPart.Budget -> budget?.let { b ->
            when {
                // the colour says how it is going; the light stays low as on the other parts, or it washes over the bars
                b.totals.percent >= 100 -> Glow(GlowFamily.Coral, GlowShape.Rising)
                else -> Glow(GlowFamily.Amber, GlowShape.Rising)
            }
        }
        DeckPart.Goals, DeckPart.Months, DeckPart.Needs -> Glow(GlowFamily.Lime, GlowShape.Rising)
        DeckPart.Credit -> credit.first().second.percent.let { p ->
            when {
                p >= 80 -> Glow(GlowFamily.Coral, GlowShape.Full)
                p >= 50 -> Glow(GlowFamily.Amber, GlowShape.Rising)
                else -> Glow(GlowFamily.Lime, GlowShape.Rising)
            }
        }
        DeckPart.Upcoming -> Glow(GlowFamily.Coral, GlowShape.Rising)
        DeckPart.Latest, null -> Glow(GlowFamily.Lime, GlowShape.Quiet)
    } }

    // holding a part anywhere its own buttons and rows are not, or a dot, opens "Arrange the dashboard"
    PartDeck(pages, glowOf, onHold = onArrange, holdLabel = "Arrange the dashboard", key = { parts.getOrNull(it)?.name ?: "rest" }) { page ->
        when (parts.getOrNull(page)) {
            DeckPart.Available -> available?.let { AvailablePart(it, greeting, today, dayNote, refresh, onOpenPlan) { sheet = DeckPart.Available } }
            DeckPart.Kept -> figures?.let { KeptPart(it.totals.income, it.totals.expense, currency) }
            DeckPart.Spent -> figures?.let { SpentPart(spendingRows(it.categories, top = 2), currency) { sheet = DeckPart.Spent } }
            DeckPart.Budget -> budget?.let { BudgetPart(it, today) { sheet = DeckPart.Budget } }
            DeckPart.Goals -> GoalsPart(data.goals) { sheet = DeckPart.Goals }
            DeckPart.Months -> MonthsPart(data.monthly) { sheet = DeckPart.Months }
            DeckPart.Trend -> trend?.let { TrendPart(it, data.categoryMonths?.currency ?: currency) { sheet = DeckPart.Trend } }
            // the 50/30/20 split needs income to measure against
            DeckPart.Needs -> shares?.let { NeedsPart(it, onMore = figures?.takeIf { f -> incomeRule(f.categories) != null }?.let { { sheet = DeckPart.Needs } }) }
            DeckPart.Credit -> CreditPart(credit)
            DeckPart.Upcoming -> UpcomingPart(upcoming, currency, today, onOpen)
            DeckPart.Latest -> LatestPart(latest, today, onOpen, onSeeAll)
            null -> rest(covered)
        }
    }
    // the fuller report behind a part: what a part leaves out (every category, limit and goal, twelve months, the 50/30/20 split) stays a tap away
    sheet?.let { which ->
        ModalBottomSheet(onDismissRequest = { sheet = null }, containerColor = MaterialTheme.colorScheme.surfaceContainerLow, dragHandle = { app.maalu.ui.components.GlowDragHandle() }) {
            // scrolls, for a long list of bills or limits
            Column(Modifier.verticalScroll(rememberScrollState()).padding(start = 16.dp, end = 16.dp, bottom = 32.dp)) {
                when (which) {
                    DeckPart.Available -> available?.let { Column(Modifier.padding(horizontal = 8.dp)) { Working(it, data.accounts.associate { a -> a.id to a.bank }) } }
                    // every category on its own line, none folded into Other: this sheet is where the full breakdown lives
                    DeckPart.Spent -> figures?.let { SpendingCard(it.categories, it.totals.currency, top = Int.MAX_VALUE) }
                    DeckPart.Months -> CashFlowCard(data.monthly, currency)
                    DeckPart.Budget, DeckPart.Goals -> BudgetGoalsCard(budget, data.goals)
                    DeckPart.Trend -> data.categoryMonths?.let { SpendingTrendCard(it, data.monthly) }
                    DeckPart.Needs -> figures?.let { NeedsWantsCard(kindShares(it.categories), it.totals.currency, incomeRule(it.categories)) }
                    else -> Unit
                }
            }
        }
    }
}

// ---- the parts ----

@Composable
private fun AvailablePart(
    a: AvailableToSpend, greeting: String?, today: LocalDate, dayNote: suspend (LocalDate) -> String?, refresh: Int, onOpenPlan: () -> Unit, onWorking: () -> Unit,
) {
    val amount = a.available.toBigDecimalOrNull() ?: BigDecimal.ZERO
    val end = LocalDate.parse(a.periodEnd)
    val short = amount.signum() < 0
    val hi = greeting?.takeIf { it.startsWith("Hi") }?.let { "$it. " }.orEmpty()
    val sentence = if (short) "${hi}You're short [${formatMoney(amount.abs().toPlainString(), a.currency)}] until ${shortDate(a.periodEnd)}."
    else "${hi}You have [${formatMoney(amount.toPlainString(), a.currency)}] to spend until ${shortDate(a.periodEnd)}. " +
        "That's [${formatMoney(perDay(amount, today, end).toPlainString(), a.currency)}] a day."
    PartFrame(
        title = "Available to spend",
        sentence = sentence,
        heroLabel = if (short) "short until ${shortDate(a.periodEnd)}, ${a.currency}" else "available to spend, ${a.currency}",
        hero = heroNumber(amount),
        below = {
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                PartPill("Show the working", onWorking)
                PartPill("Month plan", onOpenPlan)
            }
        },
    ) {
        val start = a.periodStart.takeIf { it.isNotBlank() }?.let(LocalDate::parse) ?: today.minusDays(30)
        var picked by remember { mutableStateOf(today) }
        // what the picked day holds: spent on it, or due on it; null while it is asked for, or when it could not be had
        // asked again when the figures come back new from a refresh, so the same day reads afresh
        val note by produceState<String?>(null, picked, a, refresh) { value = null; value = dayNote(picked) }
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f).semantics(mergeDescendants = true) { liveRegion = LiveRegionMode.Polite }, verticalArrangement = Arrangement.spacedBy(2.dp)) {
                Text(if (picked == today) "Today" else dayName(picked), style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                Text(note ?: " ", style = MaterialTheme.typography.titleMedium)
            }
            DayWheel(today, start.coerceAtMost(today), end.coerceAtLeast(today), onPick = { picked = it })
        }
    }
}

@Composable
private fun KeptPart(income: String, expense: String, currency: String) {
    val k = kept(income, expense).toBigDecimal()
    val share = shareOf(k.max(BigDecimal.ZERO), income.toBigDecimalOrNull() ?: BigDecimal.ZERO)
    val sentence = if (k.signum() >= 0) {
        "You kept [${formatMoney(k.toPlainString(), currency)}] this period." + (share?.let { " That's [${Math.round(it * 100)}%] of what came in." } ?: "")
    } else "You spent [${formatMoney(k.abs().toPlainString(), currency)}] more than came in this period."
    PartFrame("In and out", sentence, "kept this period, $currency", heroNumber(k)) { InOutSlabs(income, expense, currency) }
}

/** What came in against what went out, on one scale: a gap left over is what was kept, a run past it what was overspent. */
@Composable
internal fun InOutSlabs(income: String, expense: String, currency: String) {
    val inc = income.toBigDecimalOrNull()?.max(BigDecimal.ZERO) ?: BigDecimal.ZERO
    val out = expense.toBigDecimalOrNull()?.max(BigDecimal.ZERO) ?: BigDecimal.ZERO
    val most = inc.max(out).takeIf { it.signum() > 0 } ?: BigDecimal.ONE
    fun of(v: BigDecimal) = v.divide(most, 4, RoundingMode.HALF_EVEN).toFloat()
    val within = inc.min(out)
    Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(20.dp)) {
        Slab("Came in", formatMoney(inc.toPlainString(), currency), listOf(of(inc) to Modifier.background(leadInk())))
        Slab(
            "Went out", formatMoney(out.toPlainString(), currency),
            listOf(of(within) to Modifier.background(secondInk(MaterialTheme.colorScheme.onSurface.copy(alpha = 0.78f))), of(out - within) to overrun()),
        )
    }
}

@Composable
internal fun SpentPart(rows: List<SpendingRow>, currency: String, onMore: () -> Unit) {
    val top = rows.first()
    PartFrame("Where it went", spentWords(rows, currency), "of the spending went to ${top.name.lowercase()}", "${Math.round(top.share * 100)}%", below = { PartPill("Every category", onMore) }) {
        SpendingBars(rows)
    }
}

/** "[Groceries] took the most, [MVR 3,390.00]. Dining came next." */
internal fun spentWords(rows: List<SpendingRow>, currency: String): String {
    val top = rows.first()
    val next = rows.getOrNull(1)?.takeIf { it.name != "Other" }
    return "[${top.name}] took the most, [${formatMoney(top.total.toPlainString(), currency)}]." + (next?.let { " ${it.name} came next." } ?: "")
}

/** The biggest categories as thick bars, the first in the accent and the rest folded into a hatched Everything else. */
@Composable
internal fun SpendingBars(rows: List<SpendingRow>) {
    Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        rows.forEachIndexed { i, row ->
            // the first row is the filled lead one, unless it is the hatched Everything else
            val lead = i == 0 && row.name != "Other"
            Row(
                Modifier.fillMaxWidth().height((56 - 6 * i).dp).clip(RoundedCornerShape(20.dp))
                    .then(if (row.name == "Other") Modifier.hatch(hatchInk()) else Modifier.background(if (lead) leadInk() else restInk()))
                    .padding(horizontal = 18.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                val ink = if (lead) onLeadInk() else MaterialTheme.colorScheme.onSurface
                Text(if (row.name == "Other") "Everything else" else row.name, Modifier.weight(1f), color = ink, style = MaterialTheme.typography.bodyLarge, fontWeight = FontWeight.Medium)
                Text("${Math.round(row.share * 100)}%", color = ink, style = MaterialTheme.typography.bodyLarge, fontWeight = FontWeight.Medium)
            }
        }
    }
}

@Composable
private fun BudgetPart(b: Budget, today: LocalDate, onMore: () -> Unit) {
    val p = b.totals.percent
    val left = b.period?.end?.let { daysLeft(today, LocalDate.parse(it)) }
    val sentence = "You've used [$p%] of the budget" + (left?.let { ", with [$it ${if (it == 1L) "day" else "days"}] to go" } ?: "") + "." +
        (if (b.attention > 0) " [${b.attention}] ${if (b.attention == 1) "limit needs" else "limits need"} a look." else "")
    PartFrame("Budget", sentence, "of the budget used", "$p%", below = { PartPill("Every limit", onMore) }) {
        BarsThatFit(b.lines.sortedByDescending { it.percent }) { line ->
            PartBar(line.name, "${line.percent}%", line.percent, toneFor(line.percent, warn = b.warnPercent))
        }
    }
}

@Composable
internal fun GoalsPart(goals: List<Goal>, onMore: (() -> Unit)?) {
    // the goal nearest done leads; with all of them reached, the sentence says so
    val lead = goals.filterNot { it.reached }.maxByOrNull { it.percent }
    val sentence = if (lead == null) "You've reached [${if (goals.size == 1) "your goal" else "all ${goals.size} goals"}]."
    else "You're [${lead.percent}%] of the way to [${lead.name}]." +
        (lead.remaining.toBigDecimalOrNull()?.takeIf { it.signum() > 0 }?.let { " [${formatMoney(it.toPlainString(), lead.currency)}] to go." } ?: "")
    PartFrame("Goals", sentence, if (lead == null) "of your goals reached" else "saved toward ${lead.name}", "${lead?.percent ?: 100}%", below = onMore?.let { { PartPill("Every goal", it) } }) {
        BarsThatFit(goals.sortedWith(compareBy<Goal> { it.reached }.thenByDescending { it.percent })) { g ->
            // a goal saved past its target is full, not over: only a limit runs over
            PartBar(g.name, if (g.reached) "Reached" else "${g.percent}%", g.percent.coerceAtMost(100), leadInk())
        }
    }
}

@Composable
private fun TrendPart(stack: SpendingStack, currency: String, onMore: () -> Unit) {
    val months = stack.months
    val total = months.fold(BigDecimal.ZERO) { sum, m -> sum + m.total }
    val top = stack.names.first()
    val sentence = "Over the last [${months.size} months] you spent [${formatMoney(total.toPlainString(), currency)}]. " +
        "[$top] took the most, [${formatMoney(stack.total(top).toPlainString(), currency)}]."
    PartFrame("Spending by month", sentence, "spent over ${months.size} months, $currency", heroNumber(total), below = { PartPill("Month by month", onMore) }) {
        val most = months.maxOf { it.total }.takeIf { it.signum() > 0 } ?: BigDecimal.ONE
        val lead = leadInk()
        val rest = restInk()
        Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(16.dp)) {
            Row(
                Modifier.fillMaxWidth().height(180.dp).semantics(mergeDescendants = true) {
                    contentDescription = "Spending by month: " + months.joinToString(", ") { "${monthShort(it.month)} ${formatMoney(it.total.toPlainString(), currency)}" }
                },
                horizontalArrangement = Arrangement.spacedBy(10.dp), verticalAlignment = Alignment.Bottom,
            ) {
                months.forEach { m ->
                    Column(Modifier.weight(1f).fillMaxHeight(), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(3.dp, Alignment.Bottom)) {
                        // both pieces measured against one height, not each against what the one before left
                        fun tall(v: BigDecimal) = BarArea * (v.divide(most, 4, RoundingMode.HALF_EVEN).toFloat()).coerceAtLeast(0.02f)
                        val other = m.total - m.value(top)
                        // the rest above the top category; a month with nothing spent is a hatched stub
                        if (m.total.signum() == 0) Box(Modifier.fillMaxWidth().height(10.dp).clip(RoundedCornerShape(5.dp)).hatch(hatchInk()))
                        if (other.signum() > 0) Box(Modifier.fillMaxWidth().height(tall(other)).clip(RoundedCornerShape(10.dp)).background(rest))
                        if (m.value(top).signum() > 0) Box(Modifier.fillMaxWidth().height(tall(m.value(top))).clip(RoundedCornerShape(10.dp)).background(lead))
                        Text(monthShort(m.month), style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
            }
            Row(horizontalArrangement = Arrangement.spacedBy(20.dp)) {
                Swatch(lead, top)
                if (stack.hasOther) Swatch(rest, if (stack.names.last() == "Other") "Everything else" else stack.names.last())
            }
        }
    }
}

/** The height the tallest month's bar reaches, under the chart's 180dp less the month's name and the gaps. */
private val BarArea = 150.dp

@Composable
private fun Swatch(fill: Color, label: String) {
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        Box(Modifier.size(12.dp).clip(RoundedCornerShape(4.dp)).background(fill))
        Text(label, style = MaterialTheme.typography.bodyLarge, maxLines = 1, overflow = TextOverflow.Ellipsis)
    }
}

@Composable
private fun NeedsPart(shares: List<KindShare>, onMore: (() -> Unit)?) {
    fun pc(k: Kind) = Math.round((shares.firstOrNull { it.kind == k }?.share ?: 0.0) * 100)
    val unsorted = pc(Kind.Unsorted)
    val sentence = "Needs took [${pc(Kind.Need)}%] of your spending, wants [${pc(Kind.Want)}%]." +
        (if (unsorted > 0) " [$unsorted%] isn't sorted yet." else "")
    PartFrame("Needs and wants", sentence, "of the spending was needs", "${pc(Kind.Need)}%", below = onMore?.let { { PartPill("Against 50/30/20", it) } }) {
        val tones = mapOf(Kind.Need to leadInk(), Kind.Want to secondInk(MaterialTheme.colorScheme.tertiary))
        val shown = shares.filter { it.share > 0 }
        Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(16.dp)) {
            Row(Modifier.fillMaxWidth().height(64.dp), horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                shown.forEach { s ->
                    val fill = tones[s.kind]
                    Box(Modifier.weight(s.share.toFloat()).fillMaxHeight().clip(RoundedCornerShape(16.dp)).then(if (fill == null) Modifier.hatch(hatchInk()) else Modifier.background(fill)))
                }
            }
            FlowRow(horizontalArrangement = Arrangement.spacedBy(20.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                shown.forEach { s ->
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        val fill = tones[s.kind]
                        Box(Modifier.size(12.dp).clip(RoundedCornerShape(4.dp)).then(if (fill == null) Modifier.hatch(MaterialTheme.colorScheme.onSurface.copy(alpha = 0.4f)) else Modifier.background(fill)))
                        Text(s.kind.label, style = MaterialTheme.typography.bodyLarge)
                    }
                }
            }
        }
    }
}

@Composable
private fun CreditPart(cards: List<Pair<Account, CreditUsage>>) {
    // most used first; each card is in its own currency, so the figures are the top card's alone
    val (top, use) = cards.first()
    val sentence = "[${top.name}] is at [${use.percent}%] of its limit, " +
        "[${formatMoney(use.owed.toPlainString(), top.currency)}] of ${formatMoney(use.limit.toPlainString(), top.currency)}."
    PartFrame("Credit used", sentence, "of ${top.name}'s limit used", "${use.percent}%") {
        Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(20.dp)) {
            cards.take(3).forEach { (a, u) -> PartBar(a.name, "${u.percent}%", u.percent, toneFor(u.percent, warn = 50, over = 80)) }
        }
    }
}

@Composable
private fun MonthsPart(monthly: List<MonthlyPoint>, onMore: () -> Unit) {
    val rows = netRows(monthly.takeLast(6))
    val good = rows.count { it.kept.signum() > 0 }
    val shortMonth = rows.lastOrNull { it.kept.signum() < 0 }
    val sentence = "You kept money in [$good of ${rows.size}] months." +
        (shortMonth?.let { " ${monthName(it.month)} ran short." } ?: "")
    PartFrame("Six months", sentence, "months you kept money", "$good/${rows.size}", below = { PartPill("Cash flow", onMore) }) {
        val most = rows.maxOf { it.kept.abs() }.takeIf { it.signum() > 0 } ?: BigDecimal.ONE
        Row(Modifier.align(Alignment.End).width(208.dp).height(170.dp), horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.Bottom) {
            rows.forEachIndexed { i, r ->
                Column(Modifier.weight(1f).fillMaxHeight(), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(6.dp, Alignment.Bottom)) {
                    val frac = r.kept.abs().divide(most, 4, RoundingMode.HALF_EVEN).toFloat().coerceIn(0.06f, 1f)
                    Box(
                        Modifier.fillMaxWidth().fillMaxHeight(frac * 0.86f).clip(RoundedCornerShape(10.dp)).then(
                            when {
                                r.kept.signum() < 0 -> Modifier.hatch(hatchInk())
                                i == rows.lastIndex -> Modifier.background(leadInk())
                                else -> Modifier.background(restInk())
                            },
                        ),
                    )
                    Text(monthShort(r.month), style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
        }
    }
}

@Composable
private fun UpcomingPart(items: List<Transaction>, currency: String, today: LocalDate, onOpen: (Transaction) -> Unit) {
    val out = items.filter { it.type == "expense" }
    val sum = out.fold(BigDecimal.ZERO) { acc, t -> acc + ((t.baseAmount ?: t.amount).toBigDecimalOrNull() ?: BigDecimal.ZERO) }
    // the sentence is about money going out, so its count and rows are the planned spending, not planned income
    val overdue = out.count { LocalDate.parse(it.date) < today }
    val sentence = "[${formatMoney(sum.toPlainString(), currency)}] is planned to go out next." +
        (if (overdue > 0) " [$overdue] ${if (overdue == 1) "is" else "are"} overdue." else "")
    PartFrame("Coming up", sentence, "planned, $currency", heroNumber(sum)) {
        Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            out.take(3).forEach { t ->
                val late = LocalDate.parse(t.date) < today
                PartRow(t, dueWhen(LocalDate.parse(t.date), today), if (late) MaterialTheme.colorScheme.tertiary else MaterialTheme.colorScheme.onSurfaceVariant, onOpen)
            }
        }
    }
}

@Composable
private fun LatestPart(items: List<Transaction>, today: LocalDate, onOpen: (Transaction) -> Unit, onSeeAll: () -> Unit) {
    val last = items.first()
    val sentence = "The latest was [${last.title()}], [${formatMoney(last.amount, last.currency)}] ${whenWas(LocalDate.parse(last.date), today)}."
    PartFrame("Latest", sentence, below = { PartPill("See all", onSeeAll) }) {
        Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            items.take(4).forEach { t ->
                PartRow(t, whenWas(LocalDate.parse(t.date), today).removePrefix("on ").replaceFirstChar { it.uppercase() }, MaterialTheme.colorScheme.onSurfaceVariant, onOpen)
            }
        }
    }
}

// ---- the frame and its pieces ----

/** A part's layout: the sentence at the top (and anything [below] it), the visual in the middle, the big figure at the bottom. */
@Composable
internal fun PartFrame(
    // what the part is, in a small label over it, so it can be told at a glance
    title: String?,
    sentence: String, heroLabel: String? = null, hero: String? = null, below: (@Composable () -> Unit)? = null,
    // a line over the sentence, such as an account's bank and number
    above: (@Composable () -> Unit)? = null,
    // a list that may be longer than the room between the sentence and the figure: it scrolls there, centred while it fits
    scrolls: Boolean = false,
    visual: @Composable ColumnScope.() -> Unit,
) {
    val top = LocalStageTop.current + 6.dp
    val head: @Composable () -> Unit = {
        Column(Modifier.fillMaxWidth(0.9f), verticalArrangement = Arrangement.spacedBy(16.dp)) {
            title?.let { PartTitle(it) }
            above?.invoke()
            Sentence(sentence)
            below?.invoke()
        }
    }
    // a part with a list that may not fit scrolls whole, up under the header to the stage's own edge; when it fits, it is laid out
    // as any part, the list between the sentence and the figure
    if (scrolls) BoxWithConstraints(Modifier.fillMaxSize()) {
        val room = maxHeight
        val scroll = rememberScrollState()
        Column(Modifier.fillMaxSize().underStageHeader(scroll.value > 0).verticalScroll(scroll)) {
            Column(Modifier.heightIn(min = room).padding(start = 26.dp, end = 22.dp, top = top, bottom = 24.dp), verticalArrangement = Arrangement.SpaceBetween) {
                head()
                Column(Modifier.fillMaxWidth().padding(vertical = 16.dp)) { visual() }
                if (heroLabel != null && hero != null) PartHero(heroLabel, hero)
            }
        }
    }
    else Column(Modifier.fillMaxSize().padding(start = 26.dp, end = 22.dp, top = top, bottom = 24.dp)) {
        head()
        // the visual is centred in the room between the sentence and the figure, and given that room, so a list can fill it
        Column(Modifier.weight(1f).fillMaxWidth(), verticalArrangement = Arrangement.Center) { visual() }
        if (heroLabel != null && hero != null) PartHero(heroLabel, hero)
    }
}

/** What a part is, over its sentence: Instrument Serif's italic, quiet beside the sentence's Sora. */
@Composable
internal fun PartTitle(title: String) {
    Text(
        title, Modifier.semantics { heading() }, color = MaterialTheme.colorScheme.onSurfaceVariant,
        style = TextStyle(fontFamily = InstrumentSerif, fontStyle = FontStyle.Italic, fontWeight = FontWeight.Normal, fontSize = 30.sp, lineHeight = 34.sp, letterSpacing = (-0.02).em),
    )
}

/** A part's big figure with what it is above it. */
@Composable
internal fun PartHero(label: String, figure: String) {
    Column {
        // the figure's own ink, a little softer: the muted grey vanished where the light is brightest, right under the figure
        Text(label, style = MaterialTheme.typography.bodyMedium, fontWeight = FontWeight.Medium, color = MaterialTheme.colorScheme.onSurface.copy(alpha = 0.8f))
        // an exact figure ("-2,712.00", never a short "143.4K") keeps its cents at half size on the same line; a long one shrinks to fit
        val cents = Regex("""^-?[\d,]+(\.\d{2})$""").find(figure)?.groups?.get(1)?.value
        val text = if (cents == null) AnnotatedString(figure) else buildAnnotatedString {
            append(figure.dropLast(cents.length))
            withStyle(SpanStyle(fontSize = 0.5.em)) { append(cents) }
        }
        Text(
            text, Modifier.semantics { heading() }, style = HeroStyle, maxLines = 1,
            autoSize = TextAutoSize.StepBased(minFontSize = 36.sp, maxFontSize = HeroStyle.fontSize),
        )
    }
}

private val HeroStyle = TextStyle(fontFamily = InstrumentSerif, fontWeight = FontWeight.Normal, fontSize = 88.sp, lineHeight = 92.sp, letterSpacing = (-0.01).em)
private val SentenceStyle = TextStyle(fontFamily = Sora, fontWeight = FontWeight.Normal, fontSize = 17.sp, lineHeight = 25.sp)

/** How much of the ink a sentence's plain words take, so the marks in full ink carry it. */
private const val SentenceWordInk = 0.8f

/**
 * The part's sentence, all in Sora: what it marks with `[brackets]` ([sentenceRuns]) stands out by weight and ink, not by a second
 * face. The lead figure, the one the big figure repeats, is semibold in the accent; a count or a span of time ("3 months") is
 * semibold; a name (an account, a category, a goal) is medium; any other figure is regular. The marks take the full ink and the
 * plain words between them a little less, so the marks are what the eye picks out.
 */
@Composable
internal fun Sentence(text: String, tones: List<Color?> = emptyList()) {
    val accent = MaterialTheme.colorScheme.primary
    val ink = LocalContentColor.current
    val marked = buildAnnotatedString {
        // [tones] colours the marks in order, in place of the accent (the timeline's spent in red, what came in in green)
        var mark = 0
        sentenceRuns(text).forEach { r ->
            val tone = if (r.kind != null) tones.getOrNull(mark++) else null
            // a figure or a count is one word, so "MVR 169.94K" or "3 months" never breaks inside; a name breaks between its words
            // like any text, or a long one ("High protein oats and frozen chicken") is wider than the line and splits mid-word
            val word = if (r.kind == MarkKind.Name) r.text else r.text.replace(' ', '\u00A0')
            if (r.kind == null) append(r.text)
            else {
                val weight = when {
                    r.lead || tone != null || r.kind == MarkKind.Count -> FontWeight.SemiBold
                    r.kind == MarkKind.Name -> FontWeight.Medium
                    else -> FontWeight.Normal
                }
                withStyle(SpanStyle(fontWeight = weight, color = tone ?: if (r.lead) accent else ink)) { append(word) }
            }
        }
    }
    Text(marked, style = SentenceStyle, color = ink.copy(alpha = ink.alpha * SentenceWordInk))
}

@Composable
internal fun PartPill(label: String, onClick: () -> Unit) {
    Surface(onClick = onClick, shape = RoundedCornerShape(20.dp), color = frost(), border = frostBorder()) {
        Text(label, Modifier.padding(horizontal = 16.dp, vertical = 10.dp), style = MaterialTheme.typography.labelLarge)
    }
}

/** A named thick bar: what a limit, goal or card has used, on a hatched track. */
@Composable
internal fun PartBar(name: String, figure: String, percent: Int, tone: Color) {
    Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
        Row {
            Text(name, Modifier.weight(1f), style = MaterialTheme.typography.bodyLarge, maxLines = 1, overflow = TextOverflow.Ellipsis)
            Text(figure, color = tone, style = MaterialTheme.typography.bodyLarge, fontWeight = FontWeight.SemiBold)
        }
        // the track is hatched where the bar has not reached; a bar over 100 fills it, so its overrun is not hatched twice
        Box(Modifier.fillMaxWidth().height(14.dp).clip(RoundedCornerShape(7.dp)).then(if (percent > 100) Modifier else Modifier.hatch(hatchInk()))) {
            // past 100 the bar is solid up to the limit and striped for the overrun, as Budget's tiles are, not a slab of red
            if (percent > 100) Row(Modifier.fillMaxSize().clip(RoundedCornerShape(7.dp))) {
                val within = 100f / percent
                Box(Modifier.weight(within).fillMaxHeight().background(leadInk()))
                Box(Modifier.weight(1f - within).fillMaxHeight().then(overrun()))
            }
            else Box(Modifier.fillMaxWidth((percent / 100f).coerceIn(0.02f, 1f)).fillMaxHeight().clip(RoundedCornerShape(7.dp)).background(tone))
        }
    }
}

/** The first of [items] as [PartBar]s, as many as fit the part's room ([rowsThatFit]); the sentence and its pill speak for the rest. */
@Composable
private fun <T> BarsThatFit(items: List<T>, bar: @Composable (T) -> Unit) {
    BoxWithConstraints(Modifier.fillMaxWidth()) {
        // a bar is its name's line, a 10dp gap and the 14dp bar; the name grows with the font size
        val row = 24.dp * LocalDensity.current.fontScale + 24.dp
        val shown = rowsThatFit(maxHeight.value, row.value, 20f, items.size)
        Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(20.dp)) { items.take(shown).forEach { bar(it) } }
    }
}

/** Over the limit in error, past the warning in tertiary, otherwise the part's lead mark. */
@Composable
internal fun toneFor(percent: Int, warn: Int, over: Int = 100): Color = when {
    percent >= over -> MaterialTheme.colorScheme.error
    percent >= warn -> MaterialTheme.colorScheme.tertiary
    else -> leadInk()
}

/** A transaction as a see-through row: its name and a line under it, its amount on the right. */
@Composable
private fun PartRow(t: Transaction, under: String, underColor: Color, onOpen: (Transaction) -> Unit) {
    Surface(onClick = { onOpen(t) }, shape = RoundedCornerShape(20.dp), color = frost(), border = frostBorder()) {
        Row(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 12.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            Column(Modifier.weight(1f)) {
                Text(t.title(), style = MaterialTheme.typography.bodyLarge, fontWeight = FontWeight.Medium, maxLines = 1, overflow = TextOverflow.Ellipsis)
                Text(under, style = MaterialTheme.typography.bodySmall, color = underColor)
            }
            Text(formatMoney(t.amount, t.currency), style = MaterialTheme.typography.bodyLarge, fontWeight = FontWeight.SemiBold)
        }
    }
}

/**
 * The days from [start] to [end] as a wheel, later ones above, the one in the middle large: scroll or tap to pick a day, which
 * [onPick] hears. It opens on [opensOn]; [today] is marked in the accent. Seven rows tall unless [modifier] gives it another height
 * (the timeline runs it down the whole stage).
 */
@Composable
internal fun DayWheel(
    today: LocalDate, start: LocalDate, end: LocalDate, onPick: (LocalDate) -> Unit, opensOn: LocalDate = today,
    modifier: Modifier = Modifier.height(34.dp * 7),
) {
    val days = remember(start, end) { generateSequence(end) { d -> d.minusDays(1).takeIf { it >= start } }.toList() }
    val row = 34.dp
    val rowPx = with(LocalDensity.current) { row.toPx() }
    // the day in the middle, kept across a change of bounds (a refresh past midnight): the new range opens on that day, not on the
    // same row, which would now be another day and reload it
    var held by rememberSaveable { mutableStateOf(opensOn) }
    val list = remember(days) { LazyListState(firstVisibleItemIndex = days.indexOf(held).takeIf { it >= 0 } ?: days.indexOf(opensOn).coerceAtLeast(0)) }
    val scope = rememberCoroutineScope()
    val haptics = LocalHapticFeedback.current
    val middle by remember(days) { derivedStateOf { (list.firstVisibleItemIndex + Math.round(list.firstVisibleItemScrollOffset / rowPx)).coerceIn(0, days.lastIndex) } }
    // keyed on the day, not its row: when a refresh moves the period's dates, the same row is another day
    val atMiddle = days.getOrNull(middle)
    LaunchedEffect(atMiddle) { atMiddle?.let { held = it; onPick(it) } }
    LaunchedEffect(list, days) { snapshotFlow { middle }.drop(1).collect { haptics.performHapticFeedback(HapticFeedbackType.SegmentTick) } }
    BoxWithConstraints(modifier.width(52.dp)) {
    LazyColumn(
        Modifier.fillMaxSize().semantics {
            contentDescription = "Day"
            stateDescription = days.getOrNull(middle)?.let { dayName(it) }.orEmpty()
        },
        state = list,
        // half the height less half a row above and below, so the first and last days can come to the middle
        contentPadding = PaddingValues(vertical = ((maxHeight - row) / 2).coerceAtLeast(0.dp)),
        flingBehavior = rememberSnapFlingBehavior(list, SnapPosition.Center),
        horizontalAlignment = Alignment.End,
    ) {
        itemsIndexed(days) { i, d ->
            val k = abs(i - middle)
            Box(
                Modifier.height(row).fillMaxWidth().clickable(onClickLabel = "Pick ${dayName(d)}") { scope.launch { list.animateScrollToItem(i) } },
                contentAlignment = Alignment.CenterEnd,
            ) {
                Text(
                    "%02d".format(d.dayOfMonth),
                    style = TextStyle(fontFamily = Sora, fontWeight = if (k == 0) FontWeight.SemiBold else FontWeight.Normal, fontSize = if (k == 0) 28.sp else 18.sp, fontFeatureSettings = "tnum"),
                    color = if (d == today && k != 0) MaterialTheme.colorScheme.primary
                    else MaterialTheme.colorScheme.onSurface.copy(alpha = if (k == 0) 1f else (0.62f - k * 0.14f).coerceAtLeast(0.18f)),
                )
            }
        }
    }
    }
}

/** "Tue 9 Dec". */
internal fun dayName(d: LocalDate): String = "${d.dayOfWeek.getDisplayName(DateStyle.SHORT, Locale.ENGLISH)} ${shortDate(d.toString())}"

/** A named thick slab on a hatched track: [pieces] are shares of the whole width, drawn one after another. */
@Composable
internal fun Slab(name: String, figure: String, pieces: List<Pair<Float, Modifier>>) {
    Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
        Row {
            Text(name, Modifier.weight(1f), style = MaterialTheme.typography.bodyLarge)
            Text(figure, style = MaterialTheme.typography.bodyLarge, fontWeight = FontWeight.SemiBold)
        }
        Row(Modifier.fillMaxWidth().height(44.dp).clip(RoundedCornerShape(14.dp))) {
            // weighted, so each piece is its share of the whole track and not of what the one before left
            val shown = pieces.filter { it.first > 0f }
            shown.forEach { (share, fill) -> Box(Modifier.weight(share).fillMaxHeight().then(fill)) }
            // only the empty end is hatched (what was kept, or fell short): under a see-through piece the hatching showed through it
            val rest = 1f - shown.sumOf { it.first.toDouble() }.toFloat()
            if (rest > 0.001f) Box(Modifier.weight(rest).fillMaxHeight().clipToBounds().hatch(hatchInk()))
        }
    }
}

/** What ran past a limit or past what came in: a coral wash striped in deeper coral, which sits on any light where solid red shouted. */
// clipped to its own piece: the hatching starts its lines left of the box, and unclipped they ran over the mark before it
internal fun overrun(): Modifier = Modifier.clipToBounds().background(GlowFamily.Coral.main.copy(alpha = 0.14f)).hatch(GlowFamily.Coral.deep.copy(alpha = 0.32f))

/** Diagonal hatching, for what is left over or ran short. */
internal fun Modifier.hatch(ink: Color) = drawBehind {
    val step = 7.dp.toPx()
    var x = -size.height
    while (x < size.width) {
        drawLine(ink, Offset(x, size.height), Offset(x + size.height, 0f), strokeWidth = 2.dp.toPx())
        x += step
    }
}

@Composable
internal fun hatchInk() = MaterialTheme.colorScheme.onSurface.copy(alpha = 0.14f)

/**
 * A part's marks carry no hue of their own on the light stage, so they hold up over lime, amber and coral light alike: the lead mark
 * is the accent on the dark stage and the ink on the light one (olive went muddy over amber), the rest a dark step or a wash of ink.
 */
@Composable
internal fun leadInk(): Color = if (darkStage()) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurface

/** Text on a [leadInk] mark. */
@Composable
internal fun onLeadInk(): Color = if (darkStage()) MaterialTheme.colorScheme.onPrimary else Color.White

/** The marks behind the lead one. */
@Composable
internal fun restInk(): Color = if (darkStage()) MaterialTheme.colorScheme.surfaceContainerHigh else MaterialTheme.colorScheme.onSurface.copy(alpha = 0.12f)

/** A second series beside the lead one (what went out, wants): its own [dark] colour on the dark stage, a lighter ink on the light one. */
@Composable
internal fun secondInk(dark: Color): Color = if (darkStage()) dark else MaterialTheme.colorScheme.onSurface.copy(alpha = 0.4f)

@Composable
internal fun darkStage() = MaterialTheme.colorScheme.surface.luminance() < 0.5f

/**
 * A frosted pill's veil, as the mocks draw it: over a smooth gradient a blur would change nothing, so the frost is a light veil that
 * reads on the dark top of a part and on a bright glow alike (a whiter one in light mode).
 */
@Composable
internal fun frost(): Color =
    if (MaterialTheme.colorScheme.surface.luminance() < 0.5f) Color.White.copy(alpha = 0.12f) else Color.White.copy(alpha = 0.62f)

/** A frosted pill's edge: on the dark stage a very faint, thin light line; in light mode a hairline of ink. */
@Composable
internal fun frostBorder(): BorderStroke =
    if (MaterialTheme.colorScheme.surface.luminance() < 0.5f) BorderStroke(0.5.dp, Color.White.copy(alpha = 0.08f)) else BorderStroke(1.dp, Color.Black.copy(alpha = 0.06f))

/** A see-through panel over the gradient. */
@Composable
internal fun glass(): Color =
    if (MaterialTheme.colorScheme.surface.luminance() < 0.5f) Color.White.copy(alpha = 0.06f) else Color.White.copy(alpha = 0.62f)

/** "2026-11" as "November". */
private fun monthName(month: String): String =
    runCatching { LocalDate.parse("$month-01").month.getDisplayName(DateStyle.FULL, Locale.ENGLISH) }.getOrDefault(month)
