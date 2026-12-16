@file:OptIn(ExperimentalMaterial3Api::class, ExperimentalMaterial3ExpressiveApi::class)

package app.maalu.ui.screens

import androidx.compose.foundation.layout.RowScope
import app.maalu.ui.components.SecondaryButton
import app.maalu.ui.components.DangerButton
import app.maalu.ui.theme.warningInk
import app.maalu.ui.theme.incomeInk
import app.maalu.ui.components.elevation
import androidx.compose.foundation.lazy.rememberLazyListState
import app.maalu.ui.components.fadingEdges
import androidx.compose.material3.BottomSheetDefaults
import app.maalu.ui.components.GlowDragHandle
import app.maalu.ui.components.SpringBar
import app.maalu.ui.components.fadeInOnAppear
import app.maalu.ui.components.springItem
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Add
import androidx.compose.material.icons.outlined.Settings
import app.maalu.data.settingsText
import app.maalu.data.TxFilters
import androidx.compose.animation.AnimatedContent
import androidx.compose.runtime.LaunchedEffect
import app.maalu.ui.components.StageAdd
import androidx.compose.material.icons.outlined.Delete
import androidx.compose.material.icons.outlined.Edit
import app.maalu.ui.components.AlertDialog
import app.maalu.ui.components.PrimaryButton
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ExperimentalMaterial3ExpressiveApi
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import app.maalu.data.Api
import app.maalu.data.ApiResult
import app.maalu.data.Budget
import app.maalu.data.BudgetLine
import app.maalu.data.FixedLine
import app.maalu.data.movesFor
import app.maalu.data.LineMove
import androidx.compose.material3.OutlinedButton
import app.maalu.data.runsText
import app.maalu.data.repeatFormFrom
import app.maalu.data.lineFormFrom
import app.maalu.data.fixedInPeriod
import app.maalu.data.fixedFormFrom
import app.maalu.data.LineForm
import app.maalu.data.Goal
import app.maalu.data.allowed
import app.maalu.data.budgetByKind
import app.maalu.data.formatMoney
import app.maalu.data.goalNeedText
import app.maalu.data.leftText
import app.maalu.data.shortDate
import app.maalu.data.statusLabel
import app.maalu.ui.components.MoneyText
import app.maalu.ui.components.MorphTile
import app.maalu.ui.theme.ChartColors
import app.maalu.ui.theme.kindTint
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.launch
import java.time.LocalDate

/** What the limit form is opened with: nothing (a new limit), an existing limit to edit, or a finished one to repeat. */
private class LimitFormRequest(val start: LineForm?, val editingId: String?)

private class BudgetData(val budget: Budget, val goals: List<Goal>)

private sealed interface BudgetLoad {
    data object Loading : BudgetLoad
    data class Loaded(val data: BudgetData) : BudgetLoad
    data class Failed(val message: String) : BudgetLoad
}

@Composable
private fun statusColor(status: String): Color = when (status) {
    "over" -> MaterialTheme.colorScheme.error
    "warning" -> warningInk()
    else -> incomeInk()
}

/**
 * The budget for the chosen period as a deck of parts: the whole budget, then one monthly limit a part, the limits for set dates and
 * one savings goal a part. A limit or goal opens as its own page ([open], a [lineKey] or [goalKey], named on the dial by Shell). The
 * bar's "+" adds a limit or a goal; they are edited, moved between and removed from their pages.
 */
@Composable
fun BudgetScreen(
    api: Api, on: String, onPeriodsChanged: () -> Unit = {},
    open: String? = null, onOpen: (key: String, name: String) -> Unit = { _, _ -> }, onBack: () -> Unit = {},
    onShowTransactions: (TxFilters) -> Unit = {},
) {
    var attempt by remember { mutableIntStateOf(0) }
    var refreshing by remember { mutableStateOf(false) }
    var fixed by remember { mutableStateOf<FixedLine?>(null) }
    // the limit or goal last opened, so back on the deck it shows that one again
    var lastOpen by remember { mutableStateOf<String?>(null) }
    // the limit form: new (nothing to start from), an edit, or a finished limit for set dates being repeated
    var limitForm by remember { mutableStateOf<LimitFormRequest?>(null) }
    var editingGoal by remember { mutableStateOf<Goal?>(null) }
    var addingGoal by remember { mutableStateOf(false) }
    var money by remember { mutableStateOf<Goal?>(null) }
    var deleteLine by remember { mutableStateOf<BudgetLine?>(null) }
    var deleteFixed by remember { mutableStateOf<FixedLine?>(null) }
    var moving by remember { mutableStateOf<BudgetLine?>(null) }
    var history by remember { mutableStateOf<BudgetLine?>(null) }
    var settings by remember { mutableStateOf(false) }
    var deleteGoal by remember { mutableStateOf<Goal?>(null) }
    val snackbar = LocalSnackbar.current
    val scope = rememberCoroutineScope()

    val state by produceState<BudgetLoad>(BudgetLoad.Loading, on, attempt) {
        if (!refreshing) value = BudgetLoad.Loading
        value = coroutineScope {
            val b = async { api.get<Budget>("budget", mapOf("on" to on)) }
            val g = async { api.get<List<Goal>>("goals", mapOf("on" to on)) }
            when (val r = b.await()) {
                is ApiResult.Failed -> BudgetLoad.Failed(r.message)
                is ApiResult.Ok -> BudgetLoad.Loaded(BudgetData(r.data, (g.await() as? ApiResult.Ok)?.data.orEmpty()))
            }
        }
        refreshing = false
    }

    when (val s = state) {
        BudgetLoad.Loading -> Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) { CircularProgressIndicator() }
        is BudgetLoad.Failed -> LoadFailed(s.message, onRetry = { attempt++ })
        is BudgetLoad.Loaded -> {
            val b = s.data.budget
            val goals = s.data.goals
            PullToRefreshBox(isRefreshing = refreshing, onRefresh = { refreshing = true; attempt++ }, modifier = Modifier.fillMaxSize()) {
                AnimatedContent(open, label = "budget page") { key ->
                    val l = b.lines.firstOrNull { lineKey(it.id) == key }
                    val g = goals.firstOrNull { goalKey(it.id) == key }
                    when {
                        key == null -> BudgetDeck(b, goals, lastOpen, onOpen = { k, name -> lastOpen = k; onOpen(k, name) }, onSettings = { settings = true }, onFixed = { fixed = it })
                        l != null -> LimitPage(
                            api, b, l, movesFor(b.moves, l.id, b.currency),
                            onMove = { moving = l }, onHistory = { history = l },
                            onUndo = { id -> scope.launch { when (val r = api.post("budget/moves/$id/undo")) { is ApiResult.Ok -> { attempt++; snackbar?.showSnackbar("Move undone") }; is ApiResult.Failed -> snackbar?.showSnackbar(r.message.lines().first()) } } },
                            onEdit = { limitForm = LimitFormRequest(lineFormFrom(l), l.id) }, onDelete = { deleteLine = l },
                            onChanged = { refreshing = true; attempt++ }, onShowTransactions = onShowTransactions, refresh = attempt,
                        )
                        g != null -> GoalPage(g, onMoney = { money = g }, onEdit = { editingGoal = g }, onDelete = { deleteGoal = g })
                        // the limit or goal is gone (deleted here or elsewhere): back to the deck
                        else -> LaunchedEffect(key) { onBack() }
                    }
                }
            }
        }
    }
    // the bar's "+" offers a limit first, then a goal, while Budget is showing
    // a limit or goal needs the budget (its currency, its categories): offered once it has loaded
    if (state is BudgetLoad.Loaded) {
        StageAdd("Limit") { limitForm = LimitFormRequest(null, null) }
        StageAdd("Goal") { addingGoal = true }
    }

    val b = (state as? BudgetLoad.Loaded)?.data?.budget
    val budgetNow = b
    val currency = b?.currency ?: ""
    fixed?.let { f ->
        FixedSheet(
            f, currency,
            onEdit = { limitForm = LimitFormRequest(fixedFormFrom(f), f.id); fixed = null },
            onRepeat = { limitForm = LimitFormRequest(repeatFormFrom(f), null); fixed = null },
            onDelete = { deleteFixed = f; fixed = null },
            onClose = { fixed = null },
        )
    }
    moving?.let { l ->
        if (budgetNow != null) MoveMoneyDialog(api, budgetNow, l, onClose = { moving = null }) { msg -> moving = null; attempt++; scope.launch { snackbar?.showSnackbar(msg) } }
    }
    if (settings && budgetNow != null) BudgetSettingsDialog(api, budgetNow, { settings = false }) { settings = false; attempt++; onPeriodsChanged(); scope.launch { snackbar?.showSnackbar("Settings saved") } }
    history?.let { l -> MoveHistorySheet(api, l, currency, onClose = { history = null }) }
    limitForm?.let { lf ->
        if (budgetNow != null) LineFormScreen(api, currency, budgetNow, lf.start, lf.editingId, onClose = { limitForm = null }) {
            limitForm = null; attempt++
            scope.launch { snackbar?.showSnackbar(if (lf.editingId != null) "Changes saved" else "Limit added") }
        }
    }
    if (addingGoal) GoalFormScreen(api, currency, null, { addingGoal = false }) { addingGoal = false; attempt++; scope.launch { snackbar?.showSnackbar("Goal added") } }
    editingGoal?.let { g -> GoalFormScreen(api, currency, g, { editingGoal = null }) { editingGoal = null; attempt++; scope.launch { snackbar?.showSnackbar("Changes saved") } } }
    money?.let { g -> GoalMoneyDialog(api, g, { money = null }) { money = null; attempt++; scope.launch { snackbar?.showSnackbar("Saved") } } }
    deleteLine?.let { l ->
        ConfirmDelete("Delete the ${l.name} limit?", "Your transactions are not affected.", { deleteLine = null }) {
            deleteLine = null
            scope.launch {
                when (val r = api.delete("budget/lines/${l.id}")) {
                    is ApiResult.Ok -> { attempt++; snackbar?.showSnackbar("Limit deleted") }
                    is ApiResult.Failed -> snackbar?.showSnackbar(r.message.lines().first())
                }
            }
        }
    }
    deleteFixed?.let { f ->
        ConfirmDelete("Delete the ${f.name} limit?", "Your transactions are not affected.", { deleteFixed = null }) {
            deleteFixed = null
            scope.launch {
                when (val r = api.delete("budget/lines/${f.id}")) {
                    is ApiResult.Ok -> { attempt++; snackbar?.showSnackbar("Limit deleted") }
                    is ApiResult.Failed -> snackbar?.showSnackbar(r.message.lines().first())
                }
            }
        }
    }
    deleteGoal?.let { g ->
        ConfirmDelete("Delete the ${g.name} goal?", "Your accounts and transactions are not affected.", { deleteGoal = null }) {
            deleteGoal = null
            scope.launch {
                when (val r = api.delete("goals/${g.id}")) {
                    is ApiResult.Ok -> { attempt++; snackbar?.showSnackbar("Goal deleted") }
                    is ApiResult.Failed -> snackbar?.showSnackbar(r.message.lines().first())
                }
            }
        }
    }
}

@Composable
private fun ConfirmDelete(title: String, text: String, onDismiss: () -> Unit, onConfirm: () -> Unit) {
    AlertDialog(
        onDismissRequest = onDismiss, title = { Text(title) }, text = { Text(text) },
        confirmButton = { TextButton(shapes = ButtonDefaults.shapes(), onClick = onConfirm) { Text("Delete", color = MaterialTheme.colorScheme.error) } },
        dismissButton = { TextButton(shapes = ButtonDefaults.shapes(), onClick = onDismiss) { Text("Cancel") } },
    )
}

@Composable
private fun Bar(percent: Int, color: Color, height: Int = 8) {
    SpringBar(percent / 100f, color, height.dp)
}

@Composable
private fun FixedRow(f: FixedLine, currency: String) {
    val color = statusColor(f.status)
    Column(Modifier.fillMaxWidth().padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(f.name, Modifier.weight(1f), style = MaterialTheme.typography.bodyMediumEmphasized, maxLines = 1, overflow = TextOverflow.Ellipsis)
            Text(fixedWindow(f), style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        Bar(f.percent, color)
        Row {
            MoneyText(f.activity, currency, style = MaterialTheme.typography.bodySmall)
            Text(" of ", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            MoneyText(f.amount, currency, style = MaterialTheme.typography.bodySmall)
        }
    }
}

/** "1 Nov – 30 Nov · 12 days left", or when it starts or ended. */
private fun fixedWindow(f: FixedLine): String {
    val range = "${shortDate(f.startDate)} – ${shortDate(f.endDate)}"
    return when (f.state) {
        "upcoming" -> "$range · starts soon"
        "ended" -> "$range · ended"
        else -> range + (f.daysLeft?.let { " · $it ${if (it == 1) "day" else "days"} left" } ?: "")
    }
}

@Composable
private fun Fact(label: String, value: String?) {
    if (value.isNullOrBlank()) return
    Row(Modifier.fillMaxWidth()) {
        Text(label, Modifier.weight(0.35f), style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        Text(value, Modifier.weight(0.65f), style = MaterialTheme.typography.bodyMedium)
    }
}

@Composable
private fun SheetActions(onEdit: (() -> Unit)?, onDelete: (() -> Unit)?, editIsMain: Boolean = true, extra: (@Composable () -> Unit)? = null) {
    Column(Modifier.fillMaxWidth().padding(top = 8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        extra?.invoke()
        if (onEdit != null) {
            val label: @Composable RowScope.() -> Unit = { Icon(Icons.Outlined.Edit, null, Modifier.padding(end = 6.dp)); Text("Edit") }
            if (editIsMain) PrimaryButton(onClick = onEdit, modifier = Modifier.fillMaxWidth(), content = label)
            else SecondaryButton(onClick = onEdit, modifier = Modifier.fillMaxWidth(), content = label)
        }
        if (onDelete != null) DangerButton(onClick = onDelete, modifier = Modifier.fillMaxWidth()) { Icon(Icons.Outlined.Delete, null, Modifier.padding(end = 6.dp)); Text("Delete") }
    }
}

@Composable
private fun FixedSheet(f: FixedLine, currency: String, onEdit: () -> Unit, onRepeat: () -> Unit, onDelete: () -> Unit, onClose: () -> Unit) {
    ModalBottomSheet(onDismissRequest = onClose, containerColor = MaterialTheme.colorScheme.surfaceContainerLow, dragHandle = { GlowDragHandle() }) {
        Column(Modifier.fillMaxWidth().padding(horizontal = 24.dp).padding(bottom = 32.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Text(f.name, style = MaterialTheme.typography.titleMedium)
            FixedRow(f, currency)
            Fact("Left", leftText(f.available, currency))
            Fact("Categories", f.categories.joinToString(", ") { it.name })
            Text("A limit for set dates is one total for the whole stretch.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            SheetActions(onEdit, onDelete) {
                // for the stretch that follows: same name, categories and amount, starting the day after and as long
                SecondaryButton(onClick = onRepeat, modifier = Modifier.fillMaxWidth()) { Text("Repeat for the next stretch") }
            }
        }
    }
}

