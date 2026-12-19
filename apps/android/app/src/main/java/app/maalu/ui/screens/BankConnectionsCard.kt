@file:OptIn(ExperimentalMaterial3Api::class, ExperimentalMaterial3ExpressiveApi::class)

package app.maalu.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.AccountBalance
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.DatePicker
import androidx.compose.material3.DatePickerDialog
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ExperimentalMaterial3ExpressiveApi
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberDatePickerState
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
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import app.maalu.data.Api
import app.maalu.data.ApiResult
import app.maalu.data.BankConnection
import app.maalu.data.bankName
import app.maalu.data.formatAgo
import app.maalu.data.formatMoney
import app.maalu.data.readSummary
import app.maalu.data.shortDate
import app.maalu.ui.components.ConfirmDialog
import app.maalu.ui.components.DangerButton
import app.maalu.ui.components.FormRow
import app.maalu.ui.components.FormRowStyle
import app.maalu.ui.components.PrimaryButton
import app.maalu.ui.components.SegmentedPills
import app.maalu.ui.components.SecondaryButton
import androidx.compose.material.icons.outlined.CalendarMonth
import androidx.compose.ui.unit.dp as unitDp
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneOffset

/**
 * Settings > Bank connections: the banks already connected, with Read now, Change start and Remove. Connecting or
 * reconnecting BML and linking accounts stay on the web.
 */
@Composable
fun BankConnectionsCard(api: Api) {
    var tick by remember { mutableIntStateOf(0) }
    var connections by remember { mutableStateOf<List<BankConnection>?>(null) }
    var failed by remember { mutableStateOf(false) }
    var reading by remember { mutableStateOf<String?>(null) }
    var changing by remember { mutableStateOf<BankConnection?>(null) }
    var removing by remember { mutableStateOf<BankConnection?>(null) }
    val snackbar = LocalSnackbar.current
    val scope = rememberCoroutineScope()
    fun say(text: String) { scope.launch { snackbar?.showSnackbar(text) } }

    LaunchedEffect(tick) {
        when (val r = api.get<List<BankConnection>>("bank-connections")) {
            is ApiResult.Ok -> { connections = r.data; failed = false }
            is ApiResult.Failed -> if (connections == null) failed = true
        }
    }

    fun readNow(c: BankConnection) {
        if (reading != null) return
        reading = c.id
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
                }
            }
            reading = null
        }
    }

    SettingsGroup("Bank connections", Icons.Outlined.AccountBalance) {
        val list = connections
        when {
            failed -> Text("Couldn't load bank connections. Pull down to try again.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            list == null -> Text("Loading…", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            list.isEmpty() -> Text(
                "No bank is connected. Connect BML and link its accounts from Settings > Bank connections on the web.",
                style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            else -> list.forEach { c -> ConnectionBlock(c, busy = reading != null, reading = reading == c.id, onRead = { readNow(c) }, onChange = { changing = c }, onRemove = { removing = c }) }
        }
        if (list?.isNotEmpty() == true) Text(
            "Connect, reconnect or link BML accounts from Settings > Bank connections on the web.",
            style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }

    changing?.let { c -> ChangeStartDialog(api, c, onClose = { changing = null }) { msg -> changing = null; tick++; say(msg) } }
    removing?.let { c ->
        ConfirmDialog(
            "Remove the ${bankName(c.bank)} connection?",
            "Reading stops and its accounts are unlinked. Its transactions and the ledger stay; new rows wait for review. Linking comes back from the web.",
            "Remove", onDismiss = { removing = null },
            onConfirm = {
                removing = null
                scope.launch {
                    when (val r = api.delete("bank-connections/${c.id}")) {
                        is ApiResult.Ok -> { tick++; say("${bankName(c.bank)} connection removed") }
                        is ApiResult.Failed -> say(r.message.lines().first())
                    }
                }
            },
        )
    }
}

@Composable
private fun ConnectionBlock(c: BankConnection, busy: Boolean, reading: Boolean, onRead: () -> Unit, onChange: () -> Unit, onRemove: () -> Unit) {
    Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(6.dp)) {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(bankName(c.bank), style = MaterialTheme.typography.bodyLarge, modifier = Modifier.weight(1f))
            if (c.status == "reconnect") Text("Connect again", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.error)
        }
        Text(
            (if (c.lastFetchedAt != null) "Last read ${formatAgo(c.lastFetchedAt)}" else "Not read yet") + " · " +
                (c.readFrom?.let { runCatching { "from ${shortDate(it)}" }.getOrDefault("from $it") } ?: "everything the bank keeps"),
            style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        c.lastError?.takeIf { it.isNotBlank() }?.let {
            Text(it, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.error, maxLines = 3)
        }
        c.accounts.forEach { link ->
            Column(Modifier.fillMaxWidth().padding(vertical = 2.dp)) {
                Text("${link.name} · ${link.number}", style = MaterialTheme.typography.bodyMedium)
                when {
                    link.linked -> Text("Linked to ${link.accountName ?: "a Maalu account"}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    link.accountId != null && link.accountName != null -> Text("Rows go to ${link.accountName}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    else -> Text("Not linked to a Maalu account", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                Text(
                    listOfNotNull(
                        link.waiting.takeIf { it > 0 }?.let { "$it waiting for review" },
                        (link.held.toBigDecimalOrNull()?.takeIf { it.signum() > 0 })?.let { "${formatMoney(it.toPlainString(), link.currency)} held" },
                    ).joinToString(" · ").ifEmpty { null } ?: return@Column,
                    style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        }
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            SecondaryButton(onClick = onRead, enabled = !busy && c.status == "ok", modifier = Modifier.weight(1f)) { Text(if (reading) "Reading…" else "Read now") }
            SecondaryButton(onClick = onChange, enabled = !busy, modifier = Modifier.weight(1f)) { Text("Change start") }
        }
        DangerButton(onClick = onRemove, enabled = !busy, modifier = Modifier.fillMaxWidth()) { Text("Remove") }
    }
}

@Composable
private fun ChangeStartDialog(api: Api, c: BankConnection, onClose: () -> Unit, onDone: (String) -> Unit) {
    // false: everything the bank keeps (null); true: from a chosen day
    var fromDay by remember(c.id) { mutableStateOf(c.readFrom != null) }
    var day by remember(c.id) { mutableStateOf(c.readFrom ?: LocalDate.now().toString()) }
    var picking by remember { mutableStateOf(false) }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
    val scope = rememberCoroutineScope()
    AlertDialog(
        onDismissRequest = { if (!busy) onClose() },
        title = { Text("Change where ${bankName(c.bank)} reads from") },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                SegmentedPills(listOf(false to "Everything", true to "From a day"), fromDay, { fromDay = it; error = null }, enabled = !busy)
                if (fromDay) FormRow(
                    FormRowStyle("Read from", Icons.Outlined.CalendarMonth, first = true, last = true),
                    runCatching { shortDate(day) }.getOrDefault(day), "", onClick = { if (!busy) picking = true }, enabled = !busy,
                )
                Text(
                    if (fromDay) "That day's rows and later import by themselves after each read; earlier ones wait on the Import page."
                    else "The ledger reads everything the bank keeps (BML: about a year); rows still wait for review on the Import page unless the account is linked.",
                    style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                error?.let { Text(it, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall) }
            }
        },
        confirmButton = {
            TextButton(shapes = ButtonDefaults.shapes(), enabled = !busy, onClick = {
                busy = true; error = null
                val body = buildJsonObject { put("read_from", if (fromDay) JsonPrimitive(day) else JsonNull) }
                scope.launch {
                    when (val r = api.patchJson<BankConnection>("bank-connections/${c.id}", body.toString())) {
                        is ApiResult.Ok -> onDone("Reads from ${if (fromDay) day else "everything the bank keeps"}")
                        is ApiResult.Failed -> { error = r.message.lines().first(); busy = false }
                    }
                }
            }) { Text(if (busy) "Saving…" else "Save") }
        },
        dismissButton = { TextButton(shapes = ButtonDefaults.shapes(), onClick = onClose, enabled = !busy) { Text("Cancel") } },
    )
    if (picking) {
        val state = rememberDatePickerState(initialSelectedDateMillis = LocalDate.parse(day).atStartOfDay().toInstant(ZoneOffset.UTC).toEpochMilli())
        DatePickerDialog(
            onDismissRequest = { picking = false },
            confirmButton = {
                TextButton(shapes = ButtonDefaults.shapes(), onClick = {
                    state.selectedDateMillis?.let { ms -> day = Instant.ofEpochMilli(ms).atZone(ZoneOffset.UTC).toLocalDate().toString() }
                    picking = false
                }) { Text("OK") }
            },
            dismissButton = { TextButton(shapes = ButtonDefaults.shapes(), onClick = { picking = false }) { Text("Cancel") } },
        ) { DatePicker(state = state) }
    }
}
