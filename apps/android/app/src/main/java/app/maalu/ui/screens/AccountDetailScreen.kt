@file:OptIn(ExperimentalMaterial3Api::class, ExperimentalMaterial3ExpressiveApi::class, ExperimentalFoundationApi::class, ExperimentalLayoutApi::class)

package app.maalu.ui.screens

import app.maalu.ui.components.LocalStageSheets
import androidx.compose.foundation.border
import app.maalu.ui.components.underStageHeader
import app.maalu.ui.components.LocalStageTop
import app.maalu.data.periodOf
import app.maalu.data.accountGoalSentence
import app.maalu.data.heroExact
import app.maalu.data.owes
import app.maalu.data.kindLabel
import app.maalu.ui.components.LocalStageGlow
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.material3.HorizontalDivider
import app.maalu.data.CategoryTotals
import app.maalu.data.Goal
import app.maalu.data.accountBalanceSentence
import app.maalu.data.canHaveCards
import app.maalu.data.cardsOf
import app.maalu.data.cardsSentence
import app.maalu.data.creditUsage
import app.maalu.data.heroNumber
import app.maalu.data.inOutSentence
import app.maalu.data.isOverdrawn
import app.maalu.data.kept
import app.maalu.data.spendableByGroup
import app.maalu.data.spendingRows
import app.maalu.data.statementSentence
import app.maalu.ui.components.Glow
import app.maalu.ui.components.GlowFamily
import app.maalu.ui.components.GlowShape
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.verticalScroll
import androidx.compose.ui.draw.clip
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.rememberModalBottomSheetState
import java.math.BigDecimal
import app.maalu.data.label
import app.maalu.data.Span
import androidx.compose.material.icons.outlined.History
import app.maalu.ui.components.SecondaryButton
import app.maalu.ui.components.DangerButton
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import app.maalu.ui.theme.incomeInk
import app.maalu.ui.components.summaryInk
import app.maalu.ui.components.elevation
import app.maalu.ui.components.fadingEdges
import app.maalu.ui.components.fadeInOnAppear
import app.maalu.ui.components.springItem
import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.background
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.AccountBalance
import androidx.compose.material.icons.outlined.Add
import androidx.compose.material.icons.outlined.Archive
import androidx.compose.material.icons.outlined.Delete
import androidx.compose.material.icons.outlined.Edit
import androidx.compose.material.icons.outlined.Tune
import app.maalu.ui.components.AlertDialog
import app.maalu.ui.components.PrimaryButton
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ExperimentalMaterial3ExpressiveApi
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.SnackbarDuration
import androidx.compose.material3.SnackbarResult
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.runtime.snapshotFlow
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import app.maalu.data.Account
import app.maalu.data.AccountBalancePoint
import app.maalu.data.AddForm
import app.maalu.data.AdjustMode
import app.maalu.data.Api
import app.maalu.data.ApiResult
import app.maalu.data.BalanceAfter
import app.maalu.data.BalanceHistory
import app.maalu.data.Card
import app.maalu.data.CardStatement
import app.maalu.data.HistoryRange
import app.maalu.data.Totals
import app.maalu.data.Transaction
import app.maalu.data.accountEffect
import app.maalu.data.adjustJson
import app.maalu.data.adjustmentPreview
import app.maalu.data.cleanSigned
import app.maalu.data.dayLabel
import app.maalu.data.formatMoney
import app.maalu.data.groupByDay
import app.maalu.data.groupLabel
import app.maalu.data.historySummary
import app.maalu.data.repayForm
import app.maalu.data.shortDate
import app.maalu.data.suggestedMethod
import app.maalu.data.tidyRate
import app.maalu.data.title
import app.maalu.ui.components.CompactField
import app.maalu.ui.components.ConfirmDialog
import app.maalu.ui.components.LineChart
import app.maalu.ui.components.MoneyText
import app.maalu.ui.components.MorphTile
import app.maalu.ui.components.SearchPill
import app.maalu.ui.components.SegmentedPills
import app.maalu.ui.components.ChoiceChip
import app.maalu.ui.theme.ChartColors
import app.maalu.ui.theme.MoneyStyle
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import java.time.LocalDate

private const val PAGE = 30
private val TYPES = listOf<Pair<String?, String>>(null to "All", "income" to "Income", "expense" to "Expense", "transfer" to "Transfer")

/**
 * One account's page: its balance and this month's money in and out, actions (add a transaction in it, adjust the balance,
 * edit, archive, delete), a card's statement, the balance over time, and the account's own transactions, each with its effect
 * on this account and the balance right after it. [onBack] is called when the account is archived or deleted.
 */
@Composable
fun AccountDetailScreen(api: Api, accountId: String, onBack: () -> Unit) {
    var reload by remember { mutableIntStateOf(0) }
    var refreshing by remember { mutableStateOf(false) }
    var account by remember { mutableStateOf<Account?>(null) }
    var allAccounts by remember { mutableStateOf<List<Account>>(emptyList()) }
    var failed by remember { mutableStateOf<String?>(null) }
    var month by remember { mutableStateOf<Totals?>(null) }
    var period by remember { mutableStateOf<Span?>(null) }
    // something on the page didn't load (the period's in and out, its spending or its goals), as opposed to there being none of it
    var partFailed by remember { mutableStateOf(false) }
    // Latest's own rows and count, unfiltered, so a search in the list sheet never changes what Latest says
    var latest by remember { mutableStateOf<List<Transaction>?>(null) }
    var latestTotal by remember { mutableStateOf(0) }
    var latestFailed by remember { mutableStateOf(false) }
    var statement by remember { mutableStateOf<CardStatement?>(null) }
    var balances by remember { mutableStateOf<Map<String, String>>(emptyMap()) }
    var range by remember { mutableStateOf(HistoryRange.Quarter) }
    var history by remember { mutableStateOf<BalanceHistory?>(null) }

    var query by remember { mutableStateOf("") }
    var committed by remember { mutableStateOf("") }
    var type by remember { mutableStateOf<String?>(null) }
    val items = remember { mutableStateListOf<Transaction>() }
    var total by remember { mutableStateOf<Int?>(null) }
    var loadingList by remember { mutableStateOf(true) }
    var listFailed by remember { mutableStateOf(false) }
    // the search and type the rows in [items] were loaded for, so rows of another filter never show as this one's
    var itemsFor by remember { mutableStateOf<Pair<String, String?>?>(null) }
    var loadingMore by remember { mutableStateOf(false) }
    var generation by remember { mutableIntStateOf(0) }

    var selected by remember { mutableStateOf<Transaction?>(null) }
    var adding by remember { mutableStateOf(false) }
    var adjusting by remember { mutableStateOf(false) }
    var editing by remember { mutableStateOf(false) }
    var deleting by remember { mutableStateOf(false) }
    var repaying by remember { mutableStateOf<AddForm?>(null) }
    var ratesFor by remember { mutableStateOf<Account?>(null) }
    var cards by remember { mutableStateOf<List<Card>>(emptyList()) }
    // what the account spent on this period by category, and the goals that follow its balance
    var cats by remember { mutableStateOf<CategoryTotals?>(null) }
    var goals by remember { mutableStateOf<List<Goal>>(emptyList()) }
    // the fuller view behind a part: every category, or every transaction with search
    var sheet by remember { mutableStateOf<AccountSheet?>(null) }
    // closing the list sheet clears its search, so it opens fresh next time
    fun closeSheet() { sheet = null; query = ""; type = null }
    val pageState = rememberLazyListState()
    val snackbar = LocalSnackbar.current
    val scope = rememberCoroutineScope()
    val listState = rememberLazyListState()

    LaunchedEffect(query) { delay(300); committed = query.trim() }

    fun params(): Map<String, Any> = buildMap {
        put("account_id", accountId)
        if (committed.isNotEmpty()) put("q", committed)
        type?.let { put("type", it) }
    }

    // the account, what it did this month, its statement and the balance after each transaction
    LaunchedEffect(reload) {
        val a = api.get<Account>("accounts/$accountId")
        if (a is ApiResult.Failed) { failed = a.message; return@LaunchedEffect }
        val acc = (a as ApiResult.Ok).data
        account = acc
        allAccounts = (api.get<List<Account>>("accounts") as? ApiResult.Ok)?.data.orEmpty()
        cards = (api.get<List<Card>>("cards") as? ApiResult.Ok)?.data.orEmpty()
        period = api.periodOf(LocalDate.now())
        month = period?.let { (api.get<Totals>("transactions/summary", mapOf("account_id" to accountId, "date_from" to "${it.from}", "date_to" to "${it.to}")) as? ApiResult.Ok)?.data }
        val catsCall = period?.let { api.get<CategoryTotals>("transactions/categories", mapOf("account_id" to accountId, "date_from" to "${it.from}", "date_to" to "${it.to}")) }
        cats = (catsCall as? ApiResult.Ok)?.data
        val goalsCall = api.get<List<Goal>>("goals")
        goals = (goalsCall as? ApiResult.Ok)?.data.orEmpty().filter { it.account?.id == accountId }
        partFailed = month == null || catsCall is ApiResult.Failed || goalsCall is ApiResult.Failed
        when (val r = api.get<List<Transaction>>("transactions", mapOf("account_id" to accountId, "limit" to "5"))) {
            is ApiResult.Ok -> { latest = r.data; latestTotal = r.total ?: r.data.size; latestFailed = false }
            is ApiResult.Failed -> latestFailed = true
        }
        statement = if (acc.group == "card" && acc.statementDay != null) (api.get<CardStatement>("accounts/$accountId/statement") as? ApiResult.Ok)?.data else null
        balances = (api.get<List<BalanceAfter>>("accounts/$accountId/balances-after", mapOf("limit" to "500")) as? ApiResult.Ok)?.data.orEmpty().associate { it.transactionId to it.balance }
        refreshing = false
    }
    LaunchedEffect(range, reload) {
        history = (api.get<BalanceHistory>("accounts/$accountId/balance-history", mapOf("days" to "${range.days}")) as? ApiResult.Ok)?.data
    }
    LaunchedEffect(committed, type, reload) {
        generation++
        if (!refreshing) loadingList = true
        when (val r = api.get<List<Transaction>>("transactions", params() + mapOf("limit" to "$PAGE", "offset" to "0"))) {
            is ApiResult.Ok -> { items.clear(); items.addAll(r.data); total = r.total ?: r.data.size; listFailed = false; itemsFor = committed to type }
            is ApiResult.Failed -> listFailed = true
        }
        loadingList = false
    }
    LaunchedEffect(listState) {
        snapshotFlow { (listState.layoutInfo.visibleItemsInfo.lastOrNull()?.index ?: 0) to listState.layoutInfo.totalItemsCount }.collect { (last, count) ->
            val all = total ?: return@collect
            if (!loadingList && !loadingMore && items.size < all && count > 0 && last >= count - 6) {
                loadingMore = true
                val gen = generation
                val offset = items.size
                val r = api.get<List<Transaction>>("transactions", params() + mapOf("limit" to "$PAGE", "offset" to "$offset"))
                // a page fits only where it was asked for: a refresh meanwhile has a shorter list, and the next scroll asks again
                if (gen == generation && r is ApiResult.Ok && items.size == offset) items.addAll(r.data)
                loadingMore = false
            }
        }
    }

    val acc = account
    // the stage keeps the account's own light from the Accounts deck, dimmed so the page reads over it
    val report = LocalStageGlow.current
    val glow = acc?.let { Glow(accountGlow(it, overdue = statement?.state == "overdue").family, GlowShape.Quiet) }
    LaunchedEffect(glow) { report(glow) }
    when {
        failed != null -> LoadFailed(failed ?: "", onRetry = { failed = null; reload++ })
        acc == null -> Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) { CircularProgressIndicator() }
        else -> PullToRefreshBox(isRefreshing = refreshing, onRefresh = { refreshing = true; reload++ }, modifier = Modifier.fillMaxSize()) {
            val m = month
            val st = statement
            val base = m?.currency
            val spent = cats?.let { c -> spendingRows(c.categories, top = 2).takeIf { it.isNotEmpty() }?.let { c.currency to it } }
            val linked = cardsOf(cards, acc.id)
            // one calm page that scrolls: on Accounts a swipe moves to the next account, so here it only reads on down
            LazyColumn(Modifier.fillMaxSize().underStageHeader(pageState.canScrollBackward), state = pageState, contentPadding = PaddingValues(start = 26.dp, end = 22.dp, top = LocalStageTop.current + 6.dp, bottom = 40.dp)) {
                item("head") {
                    AccountHead(acc, base, history, range, { range = it }, onRetry = if (partFailed) ({ reload++ }) else null)
                }
                // a quiet account (nothing in or out this period) leaves it out rather than show two empty bars
                if (m != null && listOf(m.income, m.expense).any { (it.toBigDecimalOrNull()?.signum() ?: 0) != 0 }) item("in-out") {
                    PageSection(inOutSentence(m.income, m.expense, m.currency)) { InOutSlabs(m.income, m.expense, m.currency) }
                }
                spent?.let { (currency, rows) ->
                    item("spent") {
                        PageSection(spentWords(rows, currency)) {
                            SpendingBars(rows)
                            PartPill("Every category") { sheet = AccountSheet.Spent }
                        }
                    }
                }
                goals.forEach { g ->
                    item("goal-${g.id}") {
                        PageSection(accountGoalSentence(g)) { PartBar(g.name, if (g.reached) "Reached" else "${g.percent}%", g.percent.coerceAtMost(100), leadInk()) }
                    }
                }
                st?.let { s ->
                    item("statement") {
                        PageSection(statementSentence(s)) {
                            StatementFigures(s)
                            if ((s.remaining.toBigDecimalOrNull()?.signum() ?: 0) > 0) {
                                // Repay pays from the account the card is repaid from, when its card names one
                                val from = cards.firstOrNull { it.kind == "credit" && it.account.id == acc.id }?.repayAccount?.id
                                PartPill("Repay ${formatMoney(s.remaining, s.currency)}") { repaying = repayForm(acc, s.remaining, from) }
                            }
                        }
                    }
                }
                if (canHaveCards(acc.group) || linked.own.isNotEmpty() || linked.repaid.isNotEmpty()) item("cards") {
                    PageSection(cardsSentence(acc, linked)) {
                        AccountCardsSection(
                            api, acc, allAccounts, cards, archived = false, onRepay = { form -> repaying = form },
                            onChanged = { reload++ }, say = { msg -> scope.launch { snackbar?.showSnackbar(msg) } }, bare = true,
                        )
                    }
                }
                item("bank-ledger") { BankLedgerSection(api, acc, onChanged = { reload++ }) }
                item("latest") {
                    PageSection(latestWords(acc, latest, latestTotal, latestFailed)) {
                        // a preview that failed to refresh may hold a row since deleted, so it shows only once it loads again
                        latest.takeUnless { latestFailed }.orEmpty().forEach { t ->
                            Surface(onClick = { selected = t }, shape = RoundedCornerShape(20.dp), color = frost(), border = frostBorder()) {
                                AccountTransactionRow(t, acc, balances[t.id])
                            }
                        }
                        // always there: it is the way to search, and to try again when the list didn't load
                        PartPill("All transactions") { sheet = AccountSheet.All }
                    }
                }
                item("details") {
                    PageSection("Everything about [${acc.name}], and what you can do with it.") {
                        AccountDetails(acc, base)
                        AccountActions(
                            onAdd = if (acc.linkedBank == null) ({ adding = true }) else null,
                            onAdjust = if (acc.linkedBank == null) ({ adjusting = true }) else null,
                            onEdit = { editing = true },
                            onArchive = {
                                scope.launch {
                                    when (val r = api.post("accounts/${acc.id}/archive")) {
                                        is ApiResult.Ok -> {
                                            onBack()
                                            if (snackbar?.showSnackbar("${acc.name} archived. Find it under Archived on the Accounts list", actionLabel = "Undo", duration = SnackbarDuration.Long) == SnackbarResult.ActionPerformed) api.post("accounts/${acc.id}/unarchive")
                                        }
                                        is ApiResult.Failed -> snackbar?.showSnackbar(r.message.lines().first())
                                    }
                                }
                            },
                            onDelete = { deleting = true },
                            // a foreign-currency account can show how its currency's market rate moved
                            onRates = if (m != null && acc.currency != m.currency) ({ ratesFor = acc }) else null,
                        )
                    }
                }
            }
        }
    }

    when (sheet) {
        // every category this account spent on, none folded into Other
        AccountSheet.Spent -> ModalBottomSheet(onDismissRequest = { sheet = null }) {
            Column(Modifier.verticalScroll(rememberScrollState()).padding(start = 16.dp, end = 16.dp, bottom = 32.dp)) {
                cats?.let { SpendingCard(it.categories, it.currency, top = Int.MAX_VALUE) }
            }
        }
        // every transaction in the account, searchable, with the balance after each; closing it clears the search
        AccountSheet.All -> if (acc != null) ModalBottomSheet(
            onDismissRequest = { closeSheet() }, sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true),
        ) {
            // rows loaded for another search or type wait for this one's answer rather than show under it
            val current = !listFailed && itemsFor == (committed to type)
            val groups = if (current) groupByDay(items.toList()) else emptyList()
            SearchPill(query, { query = it.take(100) }, Modifier.padding(horizontal = 16.dp, vertical = 6.dp), placeholder = "Search this account")
            Row(Modifier.horizontalScroll(rememberScrollState()).padding(horizontal = 16.dp), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                TYPES.forEach { (value, label) -> ChoiceChip(type == value, { type = value }, { Text(label) }) }
            }
            LazyColumn(Modifier.fillMaxSize().fadingEdges(listState), state = listState, contentPadding = PaddingValues(top = 8.dp, bottom = 24.dp)) {
                if (!loadingList && listFailed) item {
                    Column(Modifier.padding(24.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        Text("Couldn't load this account's transactions.", color = MaterialTheme.colorScheme.onSurfaceVariant)
                        TextButton(onClick = { reload++ }, shapes = ButtonDefaults.shapes()) { Text("Try again") }
                    }
                }
                else if (loadingList && !current) item { Box(Modifier.fillMaxWidth().padding(24.dp), contentAlignment = Alignment.Center) { CircularProgressIndicator() } }
                else if (!loadingList && items.isEmpty()) item {
                    Text(if (committed.isNotEmpty() || type != null) "Nothing matches." else "No transactions in this account yet.", color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.padding(24.dp))
                }
                groups.forEach { (day, list) ->
                    item(key = "d-$day") { DayHeader(dayLabel(day)) }
                    items(list.size, key = { list[it].id }) { i -> Box(springItem()) {
                        val t = list[i]
                        MorphTile({ selected = t }, first = i == 0, last = i == list.lastIndex, modifier = Modifier.padding(horizontal = 16.dp).padding(bottom = 2.dp)) {
                            AccountTransactionRow(t, acc, balances[t.id])
                        }
                    } }
                }
                if (loadingMore) item { Box(Modifier.fillMaxWidth().padding(16.dp), contentAlignment = Alignment.Center) { CircularProgressIndicator() } }
            }
        }
        null -> Unit
    }

    val stageEdit = LocalStageEdit.current
    selected?.let { t ->
        // an edit moves to the stage, so the list sheet it was opened from closes rather than cover the form; the other forms (a
        // refund, a duplicate) keep their own windows while that sheet is up, or it would cover them on the stage
        androidx.compose.runtime.CompositionLocalProvider(
            LocalStageEdit provides stageEdit?.let { edit -> { tx: Transaction, saved: () -> Unit -> closeSheet(); edit(tx, saved) } },
            LocalStageSheets provides LocalStageSheets.current.takeIf { sheet != AccountSheet.All },
        ) {
            TransactionDetailHost(api, t, scope, onClose = { selected = null }, onChanged = { reload++ })
        }
    }
    if (adding && acc != null) AddTransactionScreen(
        api, onClose = { adding = false }, onSaved = { adding = false; reload++; scope.launch { snackbar?.showSnackbar("Transaction added") } }, onAdded = { reload++ },
        initial = AddForm(accountId = acc.id, rate = tidyRate(acc.exchangeRate), method = suggestedMethod(acc.group)),
    )
    ratesFor?.let { a -> RateHistorySheet(api, a, onClose = { ratesFor = null }) }
    repaying?.let { form ->
        AddTransactionScreen(api, onClose = { repaying = null }, onSaved = { repaying = null; reload++; scope.launch { snackbar?.showSnackbar("Repayment added") } }, initial = form)
    }
    if (adjusting && acc != null) AdjustBalanceDialog(api, acc, { adjusting = false }) { adjusting = false; reload++; scope.launch { snackbar?.showSnackbar("Balance adjusted") } }
    if (editing && acc != null) AccountFormScreen(api, allAccounts, acc, { editing = false }) { editing = false; reload++; scope.launch { snackbar?.showSnackbar("Changes saved") } }
    if (deleting && acc != null) {
        ConfirmDialog(
            "Delete ${acc.name}?",
            if (acc.transactionCount > 0) "Its ${acc.transactionCount} transactions stay in your history but lose this account. Archive it instead to keep them tied to it. This can't be undone." else "This can't be undone.",
            "Delete", onDismiss = { deleting = false },
            onConfirm = {
                deleting = false
                scope.launch {
                    when (val r = api.delete("accounts/${acc.id}")) {
                        is ApiResult.Ok -> { onBack(); snackbar?.showSnackbar("${acc.name} deleted") }
                        is ApiResult.Failed -> snackbar?.showSnackbar(r.message.lines().first())
                    }
                }
            },
        )
    }
}

/** The fuller views behind the page: every category, or every transaction with search. */
private enum class AccountSheet { Spent, All }

/**
 * The top of an account's page: its bank and number, the balance (or what is owed) as the figure, what it holds in a sentence, and its
 * line over 30 days, 90 days or a year with the figures that matter on it.
 */
@Composable
private fun AccountHead(a: Account, base: String?, history: BalanceHistory?, range: HistoryRange, onRange: (HistoryRange) -> Unit, onRetry: (() -> Unit)?) {
    val bal = a.balance.toBigDecimalOrNull() ?: BigDecimal.ZERO
    Column(Modifier.fillMaxWidth().padding(top = 6.dp), verticalArrangement = Arrangement.spacedBy(18.dp)) {
        AccountLine(a, base)
        // an overpaid card holds a credit, so only a balance below zero on a card or a loan is "owed"
        PartHero("${if (a.owes()) "owed" else "balance"}, ${a.currency}", heroExact(if (a.owes()) bal.abs() else bal))
        Box(Modifier.fillMaxWidth(0.94f)) { Sentence(accountBalanceSentence(a, base)) }
        onRetry?.let { PartPill("Some of this account didn't load. Try again", it) }
        Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            HistoryRange.entries.forEach { r -> ChoiceChip(range == r, { onRange(r) }, { Text(r.label) }) }
        }
        val points: List<AccountBalancePoint> = history?.points.orEmpty()
        if (points.size < 2) Text(if (history == null) "Loading…" else "Not enough history yet.", color = MaterialTheme.colorScheme.onSurfaceVariant)
        else {
            LineChart(points.map { it.balance.toDoubleOrNull() ?: 0.0 }, accountInk(a), Modifier.height(140.dp).semantics { contentDescription = "Balance history chart" })
            historySummary(points)?.let { s ->
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Summary("Start", s.start.toPlainString(), a.currency); Summary("End", s.end.toPlainString(), a.currency)
                    Summary("Low", s.low.toPlainString(), a.currency); Summary("High", s.high.toPlainString(), a.currency)
                }
            }
        }
    }
}

/** One section of an opened page: a hairline, its sentence, then what it shows, with room around it. */
@Composable
internal fun PageSection(words: String, content: @Composable ColumnScope.() -> Unit) {
    Column(Modifier.fillMaxWidth().padding(top = 36.dp), verticalArrangement = Arrangement.spacedBy(20.dp)) {
        HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.4f))
        Box(Modifier.fillMaxWidth(0.94f).padding(top = 12.dp)) { Sentence(words) }
        content()
    }
}

/** A card's statement figures on a see-through panel. */
@Composable
private fun StatementFigures(s: CardStatement) {
    Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(20.dp)).background(frost()).border(frostBorder(), RoundedCornerShape(20.dp)).padding(18.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        StatementFigure("Statement balance", s.statementBalance, s.currency)
        StatementFigure("Paid since", s.paidSince, s.currency)
        StatementFigure("Spent since (next statement)", s.spentSince, s.currency)
        StatementFigure("Owed now", s.owedNow, s.currency)
    }
}

@Composable
private fun StatementFigure(label: String, amount: String, currency: String) {
    Row(Modifier.fillMaxWidth()) {
        Text(label, Modifier.weight(1f), style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        MoneyText(amount, currency, style = MaterialTheme.typography.bodyMedium)
    }
}

/** "[BML Current] has [78 transactions]. The latest was [Hulhumale Fresh] on [Sat 12 Dec]." [latest] is null until it loads. */
private fun latestWords(a: Account, latest: List<Transaction>?, total: Int, failed: Boolean): String {
    val first = latest?.firstOrNull()
    return when {
        // a failed refresh comes first: the rows kept from before may name one since deleted
        failed -> "Couldn't load what went through [${a.name}]. All transactions tries again."
        first != null -> "[${a.name}] has [$total ${if (total == 1) "transaction" else "transactions"}]. The latest was [${first.title()}] on [${dayName(LocalDate.parse(first.date))}]."
        latest == null -> "Loading what went through [${a.name}]…"
        else -> "Nothing has gone through [${a.name}] yet."
    }
}

/** What the account is: bank, number, currency, whether it counts toward Available to spend, a card's limit and days. */
@Composable
private fun AccountDetails(a: Account, base: String?) {
    Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(20.dp)).background(frost()).border(frostBorder(), RoundedCornerShape(20.dp)).padding(horizontal = 18.dp, vertical = 6.dp)) {
        accountDetails(a, base).forEach { (label, value) -> DetailRow(label, value) }
    }
}

/**
 * A detail as its label and value, side by side with the value on the right. A long value (a note) goes under its label: beside it,
 * it took the row's whole width and squeezed the label to a letter a line.
 */
@Composable
internal fun DetailRow(label: String, value: String) {
    val labelStyle = MaterialTheme.typography.bodyMedium
    if (value.length > 24) Column(Modifier.fillMaxWidth().padding(vertical = 10.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Text(label, style = labelStyle, color = MaterialTheme.colorScheme.onSurfaceVariant)
        Text(value, style = labelStyle, fontWeight = FontWeight.Medium)
    }
    else Row(Modifier.fillMaxWidth().padding(vertical = 10.dp), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        Text(label, Modifier.weight(1f), style = labelStyle, color = MaterialTheme.colorScheme.onSurfaceVariant)
        Text(value, style = labelStyle, fontWeight = FontWeight.Medium)
    }
}

/** Every action on an account, adding a transaction first. */
@Composable
private fun AccountActions(onAdd: (() -> Unit)?, onAdjust: (() -> Unit)?, onEdit: () -> Unit, onArchive: () -> Unit, onDelete: () -> Unit, onRates: (() -> Unit)?) {
    FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        if (onAdd != null) PrimaryButton(onClick = onAdd) { Icon(Icons.Outlined.Add, null, Modifier.padding(end = 6.dp)); Text("Add transaction") }
        if (onAdjust != null) SecondaryButton(onClick = onAdjust) { Icon(Icons.Outlined.Tune, null, Modifier.padding(end = 6.dp)); Text("Adjust balance") }
        SecondaryButton(onClick = onEdit) { Icon(Icons.Outlined.Edit, null, Modifier.padding(end = 6.dp)); Text("Edit") }
        SecondaryButton(onClick = onArchive) { Icon(Icons.Outlined.Archive, null, Modifier.padding(end = 6.dp)); Text("Archive") }
        if (onRates != null) SecondaryButton(onClick = onRates) { Icon(Icons.Outlined.History, null, Modifier.padding(end = 6.dp)); Text("Rate history") }
        DangerButton(onClick = onDelete) { Icon(Icons.Outlined.Delete, null, Modifier.padding(end = 6.dp)); Text("Delete") }
    }
}

/** The details' rows; a row with nothing in it is left out. */
private fun accountDetails(a: Account, base: String?): List<Pair<String, String>> = listOfNotNull(
    "Kind" to kindLabel(a.group),
    a.linkedBank?.let { bank ->
        "Linked to" to (bank.uppercase() + (a.linkedSince?.let { runCatching { shortDate(it) }.getOrDefault(it) }?.let { " from $it" } ?: " · everything"))
    },
    a.bank?.let { "Bank" to it },
    a.accountNumber?.let { "Number" to it },
    "Currency" to (if (base != null && a.currency != base) "${a.currency} · 1 = ${tidyRate(a.exchangeRate)} $base" else a.currency),
    (if (!a.isLiability) "Counts toward Available to spend" to (if (a.spendable ?: spendableByGroup(a.group)) "Yes" else "No") else null),
    (if (a.excludeFromStats) "In reports" to "Left out" else null),
    a.creditLimit?.let { "Credit limit" to formatMoney(it, a.currency) },
    a.statementDay?.let { "Statement closes" to "Day $it" },
    a.dueDay?.let { "Payment due" to "Day $it" },
    "Transactions" to "${a.transactionCount}",
    a.description?.takeIf { it.isNotBlank() }?.let { "Note" to it },
)

@Composable
private fun Summary(label: String, amount: String, currency: String) {
    Column {
        Text(label, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        MoneyText(amount, currency, style = MaterialTheme.typography.labelMedium)
    }
}

/** The quiet row as this account sees it: the amount is the effect on its balance, with the balance right after it underneath. */
@Composable
private fun AccountTransactionRow(t: Transaction, account: Account, balanceAfter: String?) {
    val effect = accountEffect(t, account.id)
    Row(Modifier.fillMaxWidth().padding(horizontal = 14.dp, vertical = 12.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        QuietRow(
            t,
            amount = {
                MoneyText(
                    effect.amount, effect.currency, prefix = if (effect.positive) "+" else "−",
                    style = MaterialTheme.typography.bodyMedium,
                    // as everywhere else: money in green, spending red, a transfer (your own money moving) plain
                    color = when {
                        t.type == "transfer" -> MaterialTheme.colorScheme.onSurface
                        effect.positive -> incomeInk()
                        else -> MaterialTheme.colorScheme.error
                    },
                )
            },
            // planned transactions are not in the balance yet, so they have none after them
            below = balanceAfter?.takeUnless { t.planned }?.let { "Balance ${formatMoney(it, account.currency)}" },
        )
    }
}

/** Set the balance to what the bank shows, or add or take away an amount; a preview shows what it would record. */
@Composable
private fun AdjustBalanceDialog(api: Api, a: Account, onClose: () -> Unit, onDone: () -> Unit) {
    var mode by remember { mutableStateOf(AdjustMode.Balance) }
    var typed by remember { mutableStateOf("") }
    var note by remember { mutableStateOf("") }
    var error by remember { mutableStateOf<String?>(null) }
    var busy by remember { mutableStateOf(false) }
    val scope = rememberCoroutineScope()
    val preview = adjustmentPreview(a.balance, mode, typed)
    AlertDialog(
        onDismissRequest = { if (!busy) onClose() },
        title = { Text("Adjust ${a.name}") },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                SegmentedPills(
                    listOf(AdjustMode.Balance to "Set balance", AdjustMode.Amount to "Add or take away"), mode, { mode = it; error = null },
                    enabled = !busy,
                )
                CompactField(
                    typed, { typed = cleanSigned(it); error = null }, "Amount",
                    keyboard = KeyboardOptions(keyboardType = KeyboardType.Decimal), enabled = !busy, isError = error != null, suffix = a.currency,
                placeholder = if (mode == AdjustMode.Balance) "What the bank shows" else "For example -50 or 200")
                CompactField(note, { note = it.take(200) }, "Note (optional)", enabled = !busy)
                Text("Now ${formatMoney(a.balance, a.currency)}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                preview?.let { p ->
                    Text(
                        if (p.kind == null) "Nothing would change." else "Balance becomes ${formatMoney(p.after.toPlainString(), a.currency)}; records ${if (p.kind == "income") "an income" else "an expense"} of ${formatMoney(p.amount.toPlainString(), a.currency)}.",
                        style = MaterialTheme.typography.bodySmall,
                    )
                }
                error?.let { Text(it, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall) }
            }
        },
        confirmButton = {
            TextButton(shapes = ButtonDefaults.shapes(), enabled = !busy && preview != null && preview.kind != null, onClick = {
                busy = true
                scope.launch {
                    when (val r = api.postJson<kotlinx.serialization.json.JsonElement>("accounts/${a.id}/adjust", adjustJson(mode, typed, note).toString())) {
                        is ApiResult.Ok -> onDone()
                        is ApiResult.Failed -> { error = r.message.lines().first(); busy = false }
                    }
                }
            }) { Text(if (busy) "Saving…" else "Adjust") }
        },
        dismissButton = { TextButton(shapes = ButtonDefaults.shapes(), onClick = onClose, enabled = !busy) { Text("Cancel") } },
    )
}
