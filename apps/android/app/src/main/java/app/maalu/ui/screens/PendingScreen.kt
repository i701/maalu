@file:OptIn(ExperimentalMaterial3Api::class, ExperimentalMaterial3ExpressiveApi::class)

package app.maalu.ui.screens

import app.maalu.ui.components.SecondaryButton
import app.maalu.ui.components.elevation
import app.maalu.ui.components.fadingEdges
import androidx.compose.foundation.lazy.rememberLazyListState
import app.maalu.ui.components.fadeInOnAppear
import app.maalu.ui.components.springItem
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.TaskAlt
import app.maalu.ui.components.PrimaryButton
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ExperimentalMaterial3ExpressiveApi
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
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
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import app.maalu.data.Api
import app.maalu.data.ApiResult
import app.maalu.data.Approval
import app.maalu.data.SplitResult
import app.maalu.data.SplitTask
import app.maalu.data.approveLines
import app.maalu.data.dayLabel
import app.maalu.data.formatAgo
import app.maalu.data.formatMoney
import app.maalu.data.madeTotal
import app.maalu.data.pendingLines
import app.maalu.data.ruleText
import app.maalu.data.splitRequest
import app.maalu.ui.components.MoneyText
import app.maalu.ui.components.ChoiceChip
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.launch

/**
 * Pending: changes asked for with an API key (an AI agent, a script), which change nothing until you approve them (Approve makes
 * the change as you; Reject drops it), and salaries that arrived and are waiting for their split to be approved. Each card says what arrived, what an automatic
 * rule already moved, what waits, and offers Approve (makes every line that can be made, as proposed), Review and edit (the same
 * dialog as splitting by hand) and Dismiss (the salary can still be split by hand later). [onChanged] tells the badge to count again.
 */
@Composable
fun PendingScreen(api: Api, onChanged: () -> Unit) {
    val edges = rememberLazyListState()
    var tasks by remember { mutableStateOf<List<SplitTask>>(emptyList()) }
    var approvals by remember { mutableStateOf<List<Approval>>(emptyList()) }
    var loaded by remember { mutableStateOf(false) }
    // loads can overlap (a pull to refresh and the reload after a decision): each is numbered as
    // it starts, and an answer older than the one shown is dropped, so a decided card can't return
    var loadsStarted by remember { mutableIntStateOf(0) }
    var loadShown by remember { mutableIntStateOf(0) }
    var error by remember { mutableStateOf<String?>(null) }
    var reload by remember { mutableIntStateOf(0) }
    var refreshing by remember { mutableStateOf(false) }
    var busyId by remember { mutableStateOf<String?>(null) }
    var reviewing by remember { mutableStateOf<String?>(null) }
    val snackbar = LocalSnackbar.current
    val scope = rememberCoroutineScope()
    fun say(text: String) { scope.launch { snackbar?.showSnackbar(text) } }

    suspend fun load() {
        val mine = ++loadsStarted
        // both at once, so a slow one does not hold the other back
        val (t, a) = coroutineScope {
            val splits = async { api.get<List<SplitTask>>("salary-split-tasks") }
            val asked = async { api.get<List<Approval>>("approvals") }
            splits.await() to asked.await()
        }
        if (mine <= loadShown) return
        loadShown = mine
        // each list is kept as it loaded: one failing does not hide the other
        if (t is ApiResult.Ok) tasks = t.data
        if (a is ApiResult.Ok) approvals = a.data
        error = ((t as? ApiResult.Failed) ?: (a as? ApiResult.Failed))?.message
        val showing = loaded || t is ApiResult.Ok || a is ApiResult.Ok
        if (showing) error?.let { say(it.lines().first()) } // rows stay on screen: say they may be out of date
        loaded = showing
        refreshing = false
    }
    LaunchedEffect(reload) { load() }
    fun changed() { reload++; onChanged() }
    /** A decision went through: its card goes now, even if the reload after it fails, and no load started before it can bring it back. */
    fun decided(id: String) {
        approvals = approvals.filterNot { it.id == id }
        tasks = tasks.filterNot { it.id == id }
        loadShown = loadsStarted
    }
    /** After an action: the list is loaded again before its card is let go, so a decided card can't be pressed twice. */
    suspend fun reloadAfterAction() { load(); onChanged(); busyId = null }

    val list = tasks
    when {
        (!loaded || (list.isEmpty() && approvals.isEmpty())) && error != null -> LoadFailed(error ?: "", onRetry = { reload++ })
        !loaded -> Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) { CircularProgressIndicator() }
        else -> PullToRefreshBox(isRefreshing = refreshing, onRefresh = { refreshing = true; reload++ }, modifier = Modifier.fillMaxSize()) {
            if (list.isEmpty() && approvals.isEmpty()) Column(Modifier.fillMaxSize().padding(32.dp), verticalArrangement = Arrangement.spacedBy(12.dp, Alignment.CenterVertically), horizontalAlignment = Alignment.CenterHorizontally) {
                Icon(Icons.Outlined.TaskAlt, null, Modifier.size(48.dp), tint = MaterialTheme.colorScheme.onSurfaceVariant)
                Text("Nothing is waiting", style = MaterialTheme.typography.titleMedium)
                Text(
                    "What an API key (an AI agent, a script) asks to change, and the split of a salary when you have split rules, wait here for you to approve.",
                    style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant, textAlign = androidx.compose.ui.text.style.TextAlign.Center,
                )
            } else LazyColumn(Modifier.fillMaxSize().fadeInOnAppear().fadingEdges(edges), state = edges, contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                items(approvals, key = { "approval-" + it.id }) { approval -> Box(springItem()) {
                    ApprovalCard(
                        approval, busy = busyId == approval.id, enabled = busyId == null,
                        onApprove = {
                            busyId = approval.id
                            scope.launch {
                                when (val r = api.post("approvals/${approval.id}/approve")) {
                                    is ApiResult.Ok -> { decided(approval.id); say("Approved: ${approval.title}") }
                                    is ApiResult.Failed -> say(r.message.lines().first()) // it keeps waiting
                                }
                                reloadAfterAction()
                            }
                        },
                        onReject = {
                            busyId = approval.id
                            scope.launch {
                                when (val r = api.post("approvals/${approval.id}/reject")) {
                                    is ApiResult.Ok -> { decided(approval.id); say("Rejected. Nothing changed.") }
                                    is ApiResult.Failed -> say(r.message.lines().first())
                                }
                                reloadAfterAction()
                            }
                        },
                    )
                }}
                items(list, key = { it.id }) { task -> Box(springItem()) {
                    TaskCard(
                        task, busy = busyId == task.id, enabled = busyId == null,
                        onApprove = {
                            busyId = task.id
                            scope.launch {
                                when (val r = api.postJson<SplitResult>("transactions/${task.plan.salaryId}/salary-split", splitRequest(approveLines(task.plan)).toString())) {
                                    is ApiResult.Ok -> { decided(task.id); say(splitMessage(r.data)) }
                                    is ApiResult.Failed -> say(r.message.lines().first())
                                }
                                reloadAfterAction() // also after a failure: the answer may be lost though it was made
                            }
                        },
                        onReview = { reviewing = task.plan.salaryId },
                        onDismiss = {
                            busyId = task.id
                            scope.launch {
                                when (val r = api.post("salary-split-tasks/${task.id}/dismiss")) {
                                    is ApiResult.Ok -> { decided(task.id); say("Dismissed. You can still split it from the salary.") }
                                    is ApiResult.Failed -> say(r.message.lines().first())
                                }
                                reloadAfterAction()
                            }
                        },
                    )
                 }}
            }
        }
    }

    reviewing?.let { id ->
        SalarySplitDialog(api, id, onClose = { reviewing = null; changed() }, onDone = { msg -> reviewing = null; say(msg); changed() })
    }
}

/** What an API key asked to change: the title, which key and when, and every field it sent. Nothing has changed yet. */
@Composable
private fun ApprovalCard(approval: Approval, busy: Boolean, enabled: Boolean, onApprove: () -> Unit, onReject: () -> Unit) {
    Surface(modifier = Modifier.elevation(2, MaterialTheme.shapes.extraLarge), shape = MaterialTheme.shapes.extraLarge, color = MaterialTheme.colorScheme.surfaceContainerLow) {
        Column(Modifier.fillMaxWidth().padding(18.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Column {
                Text(approval.title, style = MaterialTheme.typography.titleMedium)
                Text("Asked by ${approval.keyName} · ${formatAgo(approval.createdAt)}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
            Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                approval.details.forEach { d ->
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                        Text(d.label, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.weight(0.4f))
                        Text(d.value, style = MaterialTheme.typography.bodyMedium, modifier = Modifier.weight(0.6f))
                    }
                }
            }
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                PrimaryButton(onClick = onApprove, enabled = enabled) { Text(if (busy) "Working…" else "Approve") }
                TextButton(shapes = ButtonDefaults.shapes(), onClick = onReject, enabled = enabled) { Text("Reject") }
            }
        }
    }
}

@Composable
private fun TaskCard(task: SplitTask, busy: Boolean, enabled: Boolean, onApprove: () -> Unit, onReview: () -> Unit, onDismiss: () -> Unit) {
    val plan = task.plan
    val ready = pendingLines(plan)
    val blocked = plan.items.filter { !it.ok }
    val sent = madeTotal(plan)
    Surface(modifier = Modifier.elevation(2, MaterialTheme.shapes.extraLarge), shape = MaterialTheme.shapes.extraLarge, color = MaterialTheme.colorScheme.surfaceContainerLow) {
        Column(Modifier.fillMaxWidth().padding(18.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Row(verticalAlignment = Alignment.Top) {
                Column(Modifier.weight(1f)) {
                    Text(plan.title.ifBlank { "Salary" }, style = MaterialTheme.typography.titleMedium)
                    Text((plan.salaryDate?.let { dayLabel(it) + " · " } ?: "") + plan.accountName, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                MoneyText(plan.amount, plan.currency, style = MaterialTheme.typography.titleMedium.copy(fontWeight = FontWeight.SemiBold))
            }
            if (plan.made.isNotEmpty()) Section("Already moved") {
                plan.made.forEach { m ->
                    Row { Text("${m.targetName}: ", style = MaterialTheme.typography.bodyMedium); MoneyText(m.amount, plan.currency, style = MaterialTheme.typography.bodyMedium); Text(if (m.kind == "transfer") " moved" else " set aside", style = MaterialTheme.typography.bodyMedium) }
                }
            }
            Section("Waiting for you") {
                if (ready.isEmpty()) Text("Nothing can be made right now.", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                ready.forEach { i ->
                    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.Top) {
                        Column(Modifier.weight(1f)) {
                            Text(i.targetName, style = MaterialTheme.typography.bodyMedium)
                            Text(ruleText(i.mode, i.value, plan.currency), style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                        MoneyText(i.amount, plan.currency, style = MaterialTheme.typography.bodyMedium)
                    }
                }
                blocked.forEach { i -> Text("${i.targetName}: ${i.reason ?: "can't be made"}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.error) }
            }
            if (plan.over) ChoiceChip(selected = true, onClick = {}, label = { Text("Adds up to more than the salary") })
            else Text(
                "Moving ${formatMoney(plan.total, plan.currency)}${if (sent != "0.00") " more" else ""}. ${formatMoney(plan.left, plan.currency)} stays in ${plan.accountName}.",
                style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                PrimaryButton(onClick = onApprove, enabled = enabled && ready.isNotEmpty() && !plan.over) { Text(if (busy) "Working…" else "Approve") }
                SecondaryButton(onClick = onReview, enabled = enabled) { Text("Review and edit") }
                TextButton(shapes = ButtonDefaults.shapes(), onClick = onDismiss, enabled = enabled) { Text("Dismiss") }
            }
        }
    }
}

@Composable
private fun Section(title: String, content: @Composable () -> Unit) {
    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Text(title, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        content()
    }
}
