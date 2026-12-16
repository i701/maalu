@file:OptIn(androidx.compose.material3.ExperimentalMaterial3ExpressiveApi::class)

package app.maalu.ui.screens

import app.maalu.ui.components.underStageHeader
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.heightIn
import app.maalu.ui.components.BankAvatar
import app.maalu.data.bankBrand
import app.maalu.ui.components.TileCorners
import androidx.compose.ui.graphics.Color
import app.maalu.data.comparedWith
import app.maalu.data.span
import app.maalu.data.periods
import app.maalu.data.before
import app.maalu.data.Span
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import app.maalu.ui.components.elevation
import app.maalu.data.isSummary
import androidx.compose.foundation.lazy.items
import java.math.BigDecimal
import app.maalu.ui.components.SummaryPill
import app.maalu.ui.components.SummaryHue
import app.maalu.ui.components.FlatSummary
import app.maalu.data.spendingChangeText
import app.maalu.data.shareOf
import app.maalu.data.netRows
import app.maalu.data.monthShort
import app.maalu.data.dashboardSections
import app.maalu.data.CategoryMonths
import kotlinx.coroutines.launch
import app.maalu.data.orderSections
import app.maalu.data.mergeOrder
import app.maalu.data.DashboardLayout
import app.maalu.data.DashboardStore
import app.maalu.data.DashboardSection
import androidx.compose.ui.platform.LocalContext
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.collectAsState
import androidx.compose.foundation.lazy.rememberLazyListState
import app.maalu.ui.components.SpringBar
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.KeyboardArrowLeft
import androidx.compose.material.icons.automirrored.outlined.KeyboardArrowRight
import androidx.compose.material.icons.outlined.ArrowDownward
import androidx.compose.material.icons.outlined.GridView
import androidx.compose.material.icons.outlined.ArrowUpward
import app.maalu.ui.components.Disclosure
import app.maalu.ui.components.PrimaryButton
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.LocalContentColor
import androidx.compose.material3.TextButton
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import app.maalu.data.shortDate
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import app.maalu.data.Api
import app.maalu.data.incomeRule
import app.maalu.data.Account
import app.maalu.data.ApiResult
import app.maalu.data.AvailableToSpend
import app.maalu.data.CategoryTotal
import app.maalu.data.CategoryTotals
import app.maalu.data.Totals
import app.maalu.data.dueWords
import app.maalu.data.spentWords
import app.maalu.ui.components.Glow
import app.maalu.ui.components.GlowFamily
import app.maalu.ui.components.GlowShape
import app.maalu.ui.components.LocalStageGlow
import androidx.compose.animation.Crossfade
import androidx.compose.runtime.LaunchedEffect
import app.maalu.data.Budget
import app.maalu.data.Goal
import app.maalu.data.Monthly
import app.maalu.data.MonthlyPoint
import app.maalu.data.Transaction
import app.maalu.data.kindShares
import app.maalu.data.formatMoney
import app.maalu.ui.components.MoneyText
import app.maalu.data.kept
import app.maalu.data.percentChange
import app.maalu.data.spendingRows
import app.maalu.ui.theme.Accents
import app.maalu.ui.theme.MoneyStyle
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope
import java.time.LocalDate

/** The figures for the dates shown. */
internal data class Figures(
    val totals: Totals,
    val before: Totals,
    val categories: List<CategoryTotal>,
    /** What [totals] are held against, in words. */
    val against: String,
)

internal data class DashboardData(
    /** Null when the budget period could not be had, so there are no dates to ask about. */
    val figures: Figures?,
    val available: AvailableToSpend?,
    // the page works without any of these
    val monthly: List<MonthlyPoint> = emptyList(),
    val budget: Budget? = null,
    val goals: List<Goal> = emptyList(),
    // null when the load failed, so the card does not claim there are none
    val latest: List<Transaction>? = null,
    val upcoming: List<Transaction>? = null,
    val accounts: List<Account> = emptyList(),
    val categoryMonths: CategoryMonths? = null,
    /** Whether the budget period shown is the one today is in. */
    val isCurrent: Boolean = false,
    /** Something above failed to load, so a card may be missing. */
    val partial: Boolean = false,
)

/** The cards that say something about the dates shown, in their title's figures. */
private val DatedSections = setOf(
    DashboardSection.Metrics, DashboardSection.Spending, DashboardSection.Monthly, DashboardSection.NeedsWants, DashboardSection.MoneyFlow,
)

private sealed interface State {
    data object Loading : State
    data class Ready(val data: DashboardData) : State
    data class Failed(val message: String) : State
}

/** Home: available to spend, the period's (or the chosen dates') income, spending and what was kept, and where it went. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DashboardScreen(api: Api, month: String, range: Span? = null, greeting: String? = null, onOpenPlan: () -> Unit = {}, onOpenTransactions: () -> Unit = {}) {
    // the transaction whose sheet is open
    var picked by remember { mutableStateOf<Transaction?>(null) }
    var attempt by remember { mutableIntStateOf(0) }
    // a pull keeps what is on screen and shows only the pull indicator; a new month or a retry blanks it
    var refreshing by remember { mutableStateOf(false) }
    val on = LocalDate.parse(month)
    val context = LocalContext.current
    val store = remember { DashboardStore(context.applicationContext) }
    // null until read, so a switched-off card never flashes up
    val layout by store.layout.collectAsState(initial = null)
    var arranging by remember { mutableStateOf(false) }
    val scope = rememberCoroutineScope()
    // what a day picked on Available's day wheel holds: what was spent on it, or what is due on it; null when it could not be had
    val dayNote: suspend (LocalDate) -> String? = { d ->
        val day = mapOf("date_from" to "$d", "date_to" to "$d")
        // only the planned spending, and only the first of it: the server counts the rest, however many there are
        if (d > LocalDate.now()) (api.get<List<Transaction>>("transactions", day + mapOf("planned" to "true", "type" to "expense", "limit" to "1")) as? ApiResult.Ok)
            ?.let { dueWords(it.data.firstOrNull(), it.total ?: it.data.size) }
        else (api.get<Totals>("transactions/summary", day) as? ApiResult.Ok)?.data?.let { spentWords(it.expense.toBigDecimalOrNull() ?: BigDecimal.ZERO, it.currency) }
    }

    val state by produceState<State>(State.Loading, month, range, attempt) {
        if (!refreshing) value = State.Loading
        // the API knows where the budget periods fall, so the months come before what uses them
        val monthly = api.periods(range?.to ?: on, 12)
        val periods = (monthly as? ApiResult.Ok)?.data?.months.orEmpty()
        val spans = periods.map { it.span() }
        val shown = range ?: spans.lastOrNull()
        val compared = range?.before() ?: spans.getOrNull(spans.lastIndex - 1)
        fun days(span: Span) = mapOf("date_from" to "${span.from}", "date_to" to "${span.to}")
        value = coroutineScope {
            // without the dates (the periods call failed and no range is chosen) the rest of the page still loads
            val totals = shown?.let { async { api.get<Totals>("transactions/summary", days(it)) } }
            val before = compared?.let { async { api.get<Totals>("transactions/summary", days(it)) } }
            val cats = shown?.let { async { api.get<CategoryTotals>("transactions/categories", days(it)) } }
            val avail = async { api.get<AvailableToSpend>("stats/available-to-spend") }
            // always the current period, whatever the rest of the page shows
            val budgetCall = async { api.get<Budget>("budget") }
            val categoryMonthsCall = spans.takeIf { it.isNotEmpty() }?.let {
                async { api.get<CategoryMonths>("transactions/categories/monthly", days(Span(it.first().from, it.last().to)) + ("periods" to "true")) }
            }
            val goalsCall = async { api.get<List<Goal>>("goals") }
            val latestCall = async { api.get<List<Transaction>>("transactions", mapOf("limit" to "5")) }
            val accountsCall = async { api.get<List<Account>>("accounts") }
            val upcomingCall = async { api.get<List<Transaction>>("transactions", mapOf("planned" to "true", "limit" to "5")) }
            val t = totals?.await(); val b = before?.await(); val c = cats?.await(); val a = avail.await()
            val categoryMonths = categoryMonthsCall?.await()
            val extras = listOfNotNull(monthly, a, budgetCall.await(), categoryMonths, goalsCall.await(), latestCall.await(), upcomingCall.await(), accountsCall.await())
            val today = LocalDate.now()
            val failed = listOf(t, b, c).filterIsInstance<ApiResult.Failed>().firstOrNull()
            if (failed != null) State.Failed(failed.message) else State.Ready(
                DashboardData(
                    figures = if (t is ApiResult.Ok && b is ApiResult.Ok && c is ApiResult.Ok && shown != null) {
                        Figures(t.data, b.data, c.data.categories, comparedWith(shown, custom = range != null))
                    } else null,
                    available = (a as? ApiResult.Ok)?.data,
                    monthly = periods,
                    budget = (budgetCall.await() as? ApiResult.Ok)?.data,
                    goals = (goalsCall.await() as? ApiResult.Ok)?.data.orEmpty(),
                    latest = (latestCall.await() as? ApiResult.Ok)?.data,
                    upcoming = (upcomingCall.await() as? ApiResult.Ok)?.data,
                    accounts = (accountsCall.await() as? ApiResult.Ok)?.data.orEmpty(),
                    categoryMonths = (categoryMonths as? ApiResult.Ok)?.data,
                    isCurrent = range == null && (shown?.let { today >= it.from && today <= it.to } ?: (on == today)),
                    partial = extras.any { it is ApiResult.Failed },
                ),
            )
        }
        refreshing = false
    }

    Column(Modifier.fillMaxSize()) {
        when (val s = state) {
            State.Loading -> Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) { CircularProgressIndicator() }
            is State.Failed -> LoadFailed(s.message, onRetry = { attempt++ })
            is State.Ready -> Crossfade(arranging, Modifier.fillMaxSize(), MaterialTheme.motionScheme.defaultEffectsSpec(), label = "arranging") { arrangingNow ->
            if (arrangingNow) {
                // arranging takes Home's place on the stage, quietly lit, with Cancel and Done on the bar
                val report = LocalStageGlow.current
                LaunchedEffect(Unit) { report(Glow(GlowFamily.Lime, GlowShape.Quiet)) }
                val available = s.data.available?.takeIf { s.data.isCurrent }
                val defaults = dashboardSections(hasAvailable = available != null)
                val saved = layout?.order.orEmpty()
                val shown = orderSections(saved, defaults)
                ArrangeDashboard(
                    shown, defaults, layout?.hidden.orEmpty(),
                    onSave = { arranged, off ->
                        val next = when (arranged) {
                            shown -> saved
                            defaults -> emptyList()
                            else -> mergeOrder(saved, arranged)
                        }
                        // outlives the arranging, which ends at once
                        scope.launch { store.save(DashboardLayout(next, off)) }
                    },
                    onClose = { arranging = false },
                    active = arranging,
                )
            } else PullToRefreshBox(
                isRefreshing = refreshing,
                onRefresh = { refreshing = true; attempt++ },
                modifier = Modifier.fillMaxSize(),
            ) {
                // the parts follow the arranged order, so nothing is drawn until it is read
                val (order, off) = layout ?: return@PullToRefreshBox
                // available to spend is for the current budget period only, so it is hidden for other dates
                val available = s.data.available?.takeIf { s.data.isCurrent }
                val sections = orderSections(order, dashboardSections(hasAvailable = available != null)).filter { it.id !in off }
                HomeDeck(s.data, greeting, sections, onOpenPlan = onOpenPlan, onOpen = { picked = it }, onSeeAll = onOpenTransactions, onArrange = { arranging = true }, dayNote = dayNote, refresh = attempt) { covered ->
                    // the deck's calm last page: only the cards with no part of their own
                    val figures = s.data.figures
                    val onShow = sections.filter { it !in covered && !it.isSummary && (figures != null || it !in DatedSections) }
                    val listState = rememberLazyListState()
                    LazyColumn(
                        Modifier.fillMaxSize().underStageHeader(listState.canScrollBackward),
                        state = listState,
                        contentPadding = androidx.compose.foundation.layout.PaddingValues(start = 26.dp, end = 22.dp, top = app.maalu.ui.components.LocalStageTop.current + 6.dp, bottom = 24.dp),
                        verticalArrangement = Arrangement.spacedBy(16.dp),
                    ) {
                        item(key = "end") {
                            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                                Text("That's everything.", Modifier.semantics { heading() }, style = MaterialTheme.typography.headlineSmall)
                                Text(
                                    "Hold any part, or the dots beside it, to choose what Home shows and in what order.",
                                    style = MaterialTheme.typography.bodyLarge, color = MaterialTheme.colorScheme.onSurfaceVariant,
                                )
                            }
                        }
                        if (s.data.partial) item(key = "partial") {
                            Column(Modifier.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally) {
                                Text("Part of the dashboard couldn't load.", color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodyMedium)
                                TextButton(onClick = { refreshing = true; attempt++ }, shapes = ButtonDefaults.shapes()) { Text("Try again") }
                            }
                        }
                        items(onShow, key = { it.id }) { section ->
                            when (section) {
                                // the deck's parts say these, and net worth is on Accounts, as on iOS
                                DashboardSection.Available, DashboardSection.Metrics, DashboardSection.Balance -> Unit
                                DashboardSection.Spending -> figures?.let { SpendingCard(it.categories, it.totals.currency) }
                                DashboardSection.Monthly -> figures?.let { CashFlowCard(s.data.monthly, it.totals.currency) }
                                DashboardSection.Budget -> BudgetGoalsCard(s.data.budget, s.data.goals)
                                DashboardSection.SpendingTrend -> s.data.categoryMonths?.let { SpendingTrendCard(it, s.data.monthly) }
                                DashboardSection.NeedsWants -> figures?.let { NeedsWantsCard(kindShares(it.categories), it.totals.currency, incomeRule(it.categories)) }
                                DashboardSection.MoneyFlow -> figures?.let { MoneyFlowCard(it.categories, it.totals.currency) }
                                DashboardSection.Credit -> CreditUsageCard(s.data.accounts)
                                DashboardSection.Upcoming -> TransactionsCard("Coming up", s.data.upcoming, "Nothing planned.", onOpen = { picked = it })
                                DashboardSection.Latest -> TransactionsCard("Latest transactions", s.data.latest, "No transactions yet.", onOpen = { picked = it }, onSeeAll = onOpenTransactions)
                            }
                        }
                    }
                }
            }
            }
        }
    }
    // outside the page's states, so the sheet stays while a change reloads behind it
    picked?.let { t ->
        TransactionDetailHost(api, t, scope, onClose = { picked = null }, onChanged = { refreshing = true; attempt++ })
    }
}


/**
 * How Available to spend adds up, behind Home's first part: the sum itself first (what the everyday accounts hold, less the bills, card
 * payments and goals, equal to what is left), each line with its sign, then every figure behind each line as a group of tiles, and
 * last, quietly, what is not counted. [banks] gives each account's bank by its id, for its logo.
 */
@Composable
internal fun Working(a: AvailableToSpend, banks: Map<String, String?> = emptyMap()) {
    val short = a.available.trim().startsWith("-")
    Column(verticalArrangement = Arrangement.spacedBy(24.dp)) {
        Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
            PartTitle("How it adds up")
            Text("Until ${shortDate(a.periodEnd)}, in ${a.currency}", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }

        // the sum, a line per term with its sign in the icon slot, and what it comes to
        val terms = buildList {
            add(Triple("+", "Everyday accounts", a.balance))
            if (a.bills.isNotEmpty()) add(Triple("−", "Bills still to pay", a.billsTotal))
            if (a.cardPayments.isNotEmpty()) add(Triple("−", "Credit card payments", a.cardPaymentsTotal))
            if (a.reserved.isNotEmpty()) add(Triple("−", "Set aside for goals", a.reservedTotal))
        }
        Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
            terms.forEachIndexed { i, (sign, label, amount) ->
                WorkingTile(first = i == 0, last = false, lead = { Operator(sign) }, title = label, amount = amount, currency = a.currency)
            }
            val result = if (short) MaterialTheme.colorScheme.errorContainer else MaterialTheme.colorScheme.primaryContainer
            val onResult = if (short) MaterialTheme.colorScheme.onErrorContainer else MaterialTheme.colorScheme.onPrimaryContainer
            WorkingTile(
                first = false, last = true, lead = { Operator("=", onResult) }, title = if (short) "Short by" else "Available to spend",
                amount = a.available, currency = a.currency, fill = result, ink = onResult, strong = true,
            )
        }

        WorkingGroup("In your everyday accounts") {
            a.accounts.forEachIndexed { i, acc ->
                val brand = banks[acc.id]?.let(::bankBrand)
                WorkingTile(i == 0, i == a.accounts.lastIndex, lead = { if (brand != null) BankAvatar(brand) else Initial(acc.name) }, title = acc.name, amount = acc.balance, currency = a.currency)
            }
        }
        // overdue first, as the ones to deal with
        if (a.bills.isNotEmpty()) WorkingGroup("Bills still to pay") {
            val bills = a.bills.sortedByDescending { it.overdue }
            bills.forEachIndexed { i, b ->
                WorkingTile(
                    i == 0, i == bills.lastIndex, lead = { Initial(b.title) }, title = b.title, amount = b.amount, currency = a.currency,
                    detail = shortDate(b.date), overdue = b.overdue, about = b.estimate,
                )
            }
        }
        if (a.cardPayments.isNotEmpty()) WorkingGroup("Credit card payments") {
            a.cardPayments.forEachIndexed { i, c ->
                WorkingTile(i == 0, i == a.cardPayments.lastIndex, lead = { Initial(c.title) }, title = c.title, amount = c.amount, currency = a.currency, detail = shortDate(c.date), overdue = c.overdue)
            }
        }
        if (a.reserved.isNotEmpty()) WorkingGroup("Set aside for goals") {
            a.reserved.forEachIndexed { i, g -> WorkingTile(i == 0, i == a.reserved.lastIndex, lead = { Initial(g.name) }, title = g.name, amount = g.amount, currency = a.currency) }
        }

        // what the sum leaves out, said once, in quiet ink
        val apart = a.expected.map { Triple(it.title, it.amount, "Expected ${shortDate(it.date)}") } +
            a.keptApart.map { Triple(it.name, it.balance, "Left out of Available to spend") }
        if (apart.isEmpty()) Text("Planned income is not counted until it arrives.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        else WorkingGroup("Not counted") {
            apart.forEachIndexed { i, (name, amount, note) ->
                WorkingTile(i == 0, i == apart.lastIndex, lead = { Initial(name) }, title = name, amount = amount, currency = a.currency, detail = note, quiet = true)
            }
        }
    }
}

/** A heading over a group of the working's tiles. */
@Composable
private fun WorkingGroup(title: String, content: @Composable () -> Unit) {
    Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
        Text(title, Modifier.padding(start = 4.dp, bottom = 6.dp).semantics { heading() }, style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.onSurfaceVariant)
        content()
    }
}

/**
 * One line of the working as a tile of a grouped list, shaped as the forms' tiles are (big corners on the outside of its group, small
 * between neighbours) but not pressable: a mark in the icon slot, the name with a quiet line under it, the amount on the right. An
 * overdue one says so in a coral pill; a [quiet] one (not counted) is in fainter ink.
 */
@Composable
private fun WorkingTile(
    first: Boolean, last: Boolean, lead: @Composable () -> Unit, title: String, amount: String, currency: String,
    detail: String? = null, overdue: Boolean = false, quiet: Boolean = false, strong: Boolean = false,
    /** An estimate (a bill that varies): the amount reads "about …". */
    about: Boolean = false,
    fill: Color = MaterialTheme.colorScheme.surfaceContainerLow, ink: Color = MaterialTheme.colorScheme.onSurface,
) {
    val top = if (first) TileCorners.Outer else TileCorners.Inner
    val bottom = if (last) TileCorners.Outer else TileCorners.Inner
    val shape = RoundedCornerShape(topStart = top, topEnd = top, bottomStart = bottom, bottomEnd = bottom)
    Surface(Modifier.fillMaxWidth().elevation(1, shape), shape = shape, color = fill, contentColor = if (quiet) ink.copy(alpha = 0.7f) else ink) {
        Row(
            Modifier.fillMaxWidth().heightIn(min = 60.dp).padding(horizontal = 16.dp, vertical = 10.dp),
            verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            Box(Modifier.size(36.dp), contentAlignment = Alignment.Center) { lead() }
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                Text(title, style = MaterialTheme.typography.bodyLarge, fontWeight = if (strong) FontWeight.SemiBold else null, maxLines = 1, overflow = androidx.compose.ui.text.style.TextOverflow.Ellipsis)
                if (detail != null || overdue) Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    if (overdue) Surface(shape = CircleShape, color = MaterialTheme.colorScheme.errorContainer, contentColor = MaterialTheme.colorScheme.onErrorContainer) {
                        Text("Overdue", Modifier.padding(horizontal = 8.dp, vertical = 2.dp), style = MaterialTheme.typography.labelSmall)
                    }
                    detail?.let { Text(it, style = MaterialTheme.typography.bodySmall, color = LocalContentColor.current.copy(alpha = 0.7f), maxLines = 1, overflow = androidx.compose.ui.text.style.TextOverflow.Ellipsis) }
                }
            }
            Row(verticalAlignment = Alignment.CenterVertically) {
                if (about) Text("about ", style = MaterialTheme.typography.bodyMedium, color = LocalContentColor.current.copy(alpha = 0.7f))
                MoneyText(amount, currency, style = (if (strong) MaterialTheme.typography.titleMedium else MaterialTheme.typography.bodyLarge).copy(fontWeight = FontWeight.SemiBold))
            }
        }
    }
}

/** The sign of a term of the sum, in a small round slot. */
@Composable
private fun Operator(sign: String, ink: Color = MaterialTheme.colorScheme.onSurfaceVariant) {
    Box(Modifier.size(32.dp).clip(CircleShape).background(ink.copy(alpha = 0.1f)), contentAlignment = Alignment.Center) {
        Text(sign, style = MaterialTheme.typography.titleMedium, color = ink)
    }
}

/** A round slot with a name's first letter, as the lists draw a vendor or a subscription. */
@Composable
private fun Initial(name: String) {
    Box(Modifier.size(32.dp).clip(CircleShape).background(MaterialTheme.colorScheme.surfaceContainerHighest), contentAlignment = Alignment.Center) {
        Text(name.firstOrNull()?.uppercase() ?: "·", style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
}

/** What was kept, how spending moved, and the income split into kept and spent with the last six months' bars. */
/** Ranked bars: the six biggest categories and the rest as Other. */
@Composable
internal fun SpendingCard(categories: List<CategoryTotal>, currency: String, top: Int = 6) {
    val rows = spendingRows(categories, top)
    Surface(modifier = Modifier.elevation(2, MaterialTheme.shapes.extraLarge), shape = MaterialTheme.shapes.extraLarge, color = MaterialTheme.colorScheme.surfaceContainerLow) {
        Column(Modifier.fillMaxWidth().padding(20.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Text("Spending by category", Modifier.semantics { heading() }, style = MaterialTheme.typography.titleMedium)
            if (rows.isEmpty()) {
                Text("No spending in these dates.", color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
            rows.forEach { row ->
                val color = Accents[row.color] ?: MaterialTheme.colorScheme.outline
                Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Row {
                        Text(row.name, Modifier.weight(1f), style = MaterialTheme.typography.bodyMedium)
                        MoneyText(row.total.toPlainString(), currency, style = MaterialTheme.typography.bodyMedium)
                    }
                    SpringBar(row.share.toFloat(), color, 8.dp)
                }
            }
        }
    }
}
