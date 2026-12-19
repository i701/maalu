@file:OptIn(ExperimentalMaterial3Api::class, ExperimentalMaterial3ExpressiveApi::class, ExperimentalLayoutApi::class)

package app.maalu.ui.screens

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ExperimentalMaterial3ExpressiveApi
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import app.maalu.data.Account
import app.maalu.data.Api
import app.maalu.data.ApiResult
import app.maalu.data.BankConnection
import app.maalu.data.BankLedgerRow
import app.maalu.data.BankLedgerSummary
import app.maalu.data.Transaction
import app.maalu.data.bankAccountFor
import app.maalu.data.bankGapText
import app.maalu.data.bankName
import app.maalu.data.bankRowStatusLabel
import app.maalu.data.bankRowWhen
import app.maalu.data.connectionForAccount
import app.maalu.data.formatAgo
import app.maalu.data.formatMoney
import app.maalu.data.readSummary
import app.maalu.ui.components.ChoiceChip
import app.maalu.ui.components.MoneyText
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import java.math.BigDecimal

/**
 * An account's bank ledger on its page ("From BML"): what the bank says it holds next to what Maalu says, why they differ,
 * the bank's rows (waiting, left out, not settled yet, or all), each with Leave out or Bring back, and Read now.
 * Linking and unlinking stay on the web; this only works with what is already linked.
 */
@Composable
fun BankLedgerSection(api: Api, acc: Account, onChanged: () -> Unit) {
    var tick by remember { mutableIntStateOf(0) }
    var summary by remember { mutableStateOf<BankLedgerSummary?>(null) }
    var connections by remember { mutableStateOf<List<BankConnection>>(emptyList()) }
    var loaded by remember { mutableStateOf(false) }
    var show by remember { mutableStateOf<String?>(null) }
    val rows = remember { mutableStateListOf<BankLedgerRow>() }
    var total by remember { mutableIntStateOf(0) }
    var loadingRows by remember { mutableStateOf(false) }
    var loadingMore by remember { mutableStateOf(false) }
    var busy by remember { mutableStateOf(false) }
    var reading by remember { mutableStateOf(false) }
    var selected by remember { mutableStateOf<Transaction?>(null) }
    val snackbar = LocalSnackbar.current
    val scope = rememberCoroutineScope()

    LaunchedEffect(acc.id, tick) {
        val conns = (api.get<List<BankConnection>>("bank-connections") as? ApiResult.Ok)?.data.orEmpty()
        connections = conns
        summary = (api.get<BankLedgerSummary>("bank-connections/accounts/${acc.id}/summary") as? ApiResult.Ok)?.data
        loaded = true
    }
    LaunchedEffect(acc.id, tick, show) {
        if (summary == null) return@LaunchedEffect
        loadingRows = true
        val params = buildMap {
            put("limit", "50"); put("offset", "0")
            show?.let { put("show", it) }
        }
        when (val r = api.get<List<BankLedgerRow>>("bank-connections/accounts/${acc.id}/rows", params)) {
            is ApiResult.Ok -> { rows.clear(); rows.addAll(r.data); total = r.total ?: r.data.size }
            is ApiResult.Failed -> { rows.clear(); total = 0 }
        }
        loadingRows = false
    }

    fun say(text: String) { scope.launch { snackbar?.showSnackbar(text) } }

    fun readNow(c: BankConnection) {
        if (reading) return
        reading = true
        scope.launch {
            val before = c.readEndedAt
            when (val r = api.post("bank-connections/${c.id}/read")) {
                is ApiResult.Failed -> say(r.message.lines().first())
                is ApiResult.Ok -> {
                    say("Reading ${bankName(c.bank)}…")
                    var done = false
                    repeat(45) {
                        if (!done) {
                            delay(2000)
                            val list = (api.get<List<BankConnection>>("bank-connections") as? ApiResult.Ok)?.data
                            val now = list?.firstOrNull { it.id == c.id }
                            if (now == null || (now.readEndedAt != null && now.readEndedAt != before)) {
                                done = true
                                connections = list.orEmpty()
                                if (now == null) say("The connection is gone.")
                                else if (now.status == "reconnect") say("The bank refused the stored sign-in. Connect it again on the web.")
                                else say(readSummary(now.bank, now.accounts))
                            }
                        }
                    }
                    if (!done) say("Still reading. Pull down to refresh later.")
                    tick++
                    onChanged()
                }
            }
            reading = false
        }
    }

    fun leaveOut(row: BankLedgerRow) {
        if (busy) return
        busy = true
        scope.launch {
            when (val r = api.post("bank-connections/entries/${row.id}/leave-out")) {
                is ApiResult.Ok -> { say("Left out"); tick++; onChanged() }
                is ApiResult.Failed -> say(r.message.lines().first())
            }
            busy = false
        }
    }

    fun bringBack(row: BankLedgerRow) {
        if (busy) return
        busy = true
        scope.launch {
            when (val r = api.post("bank-connections/entries/${row.id}/bring-back")) {
                is ApiResult.Ok -> { say("Brought back"); tick++; onChanged() }
                is ApiResult.Failed -> say(r.message.lines().first())
            }
            busy = false
        }
    }

    fun openRow(row: BankLedgerRow) {
        val id = row.transactionId ?: return
        scope.launch {
            when (val r = api.get<Transaction>("transactions/$id")) {
                is ApiResult.Ok -> selected = r.data
                is ApiResult.Failed -> say(r.message.lines().first())
            }
        }
    }

    val s = summary
    if (loaded && s != null) {
        val bank = bankName(s.bank)
        val conn = connectionForAccount(connections, acc)
        val link = conn?.let { bankAccountFor(it, acc) }
        val bankBal = s.bankBalance?.let { formatMoney(it, acc.currency) }
        val maaluBal = formatMoney(s.maaluBalance, acc.currency)
        val words = buildString {
            if (s.readAt != null) append("$bank was last read ${formatAgo(s.readAt)}. ") else append("$bank has not been read yet. ")
            if (bankBal != null) append("$bank says [$bankBal] and Maalu says [$maaluBal]. ") else append("Maalu says [$maaluBal]. ")
            append(bankGapText(s, acc.currency)).append(".")
        }
        PageSection(words) {
            Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                if (conn?.status == "reconnect") {
                    Text(
                        "$bank refused the stored sign-in. Connect BML again from Settings > Bank connections on the web.",
                        style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.error,
                    )
                }
                Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    if (conn != null && link?.canFetch != false) {
                        if (conn.status == "ok") PartPill(if (reading) "Reading…" else "Read now") { if (!reading) readNow(conn) }
                    }
                    if (link != null && !link.linked && link.accountId == null) {
                        Text(
                            "This bank account is not linked to a Maalu account. Link it from Settings > Bank connections on the web.",
                            style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.weight(1f),
                        )
                    }
                }
                Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    ChoiceChip(show == null, { show = null }, { Text("All") })
                    ChoiceChip(show == "waiting", { show = "waiting" }, { Text("Waiting (${s.waiting})") })
                    ChoiceChip(show == "left_out", { show = "left_out" }, { Text("Left out (${s.leftOut})") })
                    ChoiceChip(show == "not_settled", { show = "not_settled" }, { Text("Not settled (${s.notSettled})") })
                }
                if (loadingRows) Box(Modifier.fillMaxWidth().padding(16.dp), contentAlignment = Alignment.Center) { CircularProgressIndicator() }
                else if (rows.isEmpty()) Text(
                    when (show) {
                        "waiting" -> "No rows are waiting."
                        "left_out" -> "No rows are left out."
                        "not_settled" -> "Nothing is waiting to settle at the bank."
                        else -> "The bank reported no rows yet."
                    },
                    style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                rows.forEach { row ->
                    BankLedgerRowCard(row, busy, onOpen = { openRow(row) }, onLeaveOut = { leaveOut(row) }, onBringBack = { bringBack(row) })
                }
                if (rows.size in 1 until total) {
                    PartPill(if (loadingMore) "Loading…" else "Show more (${total - rows.size})") {
                        if (!loadingMore) {
                            loadingMore = true
                            scope.launch {
                                val params = buildMap {
                                    put("limit", "50"); put("offset", "${rows.size}")
                                    show?.let { put("show", it) }
                                }
                                val r = api.get<List<BankLedgerRow>>("bank-connections/accounts/${acc.id}/rows", params)
                                if (r is ApiResult.Ok) rows.addAll(r.data) else say("Couldn't load more rows.")
                                loadingMore = false
                            }
                        }
                    }
                }
            }
        }
    }

    selected?.let { t ->
        TransactionDetailHost(api, t, scope, onClose = { selected = null }, onChanged = { selected = null; tick++; onChanged() })
    }
}

@Composable
private fun BankLedgerRowCard(row: BankLedgerRow, busy: Boolean, onOpen: () -> Unit, onLeaveOut: () -> Unit, onBringBack: () -> Unit) {
    val matched = row.status == "matched" && row.transactionId != null
    val shape = RoundedCornerShape(16.dp)
    Surface(
        onClick = onOpen, enabled = matched && !busy, shape = shape,
        color = frost(), border = frostBorder(), modifier = Modifier.fillMaxWidth(),
    ) {
        Row(Modifier.padding(horizontal = 14.dp, vertical = 10.dp), verticalAlignment = Alignment.Top, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                Text(row.description.ifBlank { row.bankKind.ifBlank { "Bank row" } }, style = MaterialTheme.typography.bodyMedium, maxLines = 2, overflow = TextOverflow.Ellipsis)
                val bits = listOfNotNull(
                    bankRowWhen(row),
                    row.bankKind.takeIf { it.isNotBlank() },
                    if (row.state == "today") "Not settled yet" else null,
                )
                Text(bits.joinToString(" · "), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                row.balanceAfter?.let {
                    Text("Balance after ${formatMoney(it, row.currency)}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Surface(shape = CircleShape, color = MaterialTheme.colorScheme.surfaceContainerHighest) {
                        Text(
                            bankRowStatusLabel(row.status), Modifier.padding(horizontal = 8.dp, vertical = 2.dp),
                            style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                    when {
                        row.status == "new" -> TextButton(shapes = ButtonDefaults.shapes(), onClick = onLeaveOut, enabled = !busy) {
                            Text("Leave out", color = MaterialTheme.colorScheme.error)
                        }
                        row.status == "ignored" -> TextButton(shapes = ButtonDefaults.shapes(), onClick = onBringBack, enabled = !busy) { Text("Bring back") }
                    }
                }
            }
            val incoming = row.type == "income"
            MoneyText(
                row.amount, row.currency, prefix = if (incoming) "+" else "−",
                color = if (incoming) app.maalu.ui.theme.incomeInk() else MaterialTheme.colorScheme.error,
                style = MaterialTheme.typography.bodyMedium.copy(fontWeight = FontWeight.Medium),
            )
        }
    }
}
