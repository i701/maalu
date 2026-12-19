@file:OptIn(ExperimentalMaterial3Api::class, ExperimentalMaterial3ExpressiveApi::class, ExperimentalLayoutApi::class)

package app.maalu.ui.screens

import app.maalu.data.leftOutOf
import app.maalu.ui.theme.Iosevka
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.unit.sp
import app.maalu.ui.components.LocalStageTop
import app.maalu.ui.components.StageAdd
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.border
import androidx.compose.ui.semantics.onClick
import app.maalu.data.heroNumber
import app.maalu.data.isOverdrawn
import app.maalu.data.netWorthSentence
import app.maalu.data.heroExact
import app.maalu.data.owes
import android.content.ClipData
import androidx.compose.foundation.clickable
import androidx.compose.material.icons.outlined.ContentCopy
import androidx.compose.ui.platform.ClipEntry
import androidx.compose.ui.platform.LocalClipboard
import androidx.compose.ui.unit.em
import app.maalu.data.Goal
import app.maalu.data.Fact
import app.maalu.data.FactTone
import app.maalu.data.accountFacts
import app.maalu.data.accountLine
import app.maalu.data.accountPartSentence
import app.maalu.ui.components.LineChart
import app.maalu.ui.theme.incomeInk
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.ui.graphics.Color
import app.maalu.ui.components.Glow
import app.maalu.ui.components.GlowFamily
import app.maalu.ui.components.GlowShape
import app.maalu.ui.theme.Lime
import app.maalu.ui.theme.OnLime
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import app.maalu.ui.theme.warningInk
import app.maalu.ui.theme.incomeInk
import app.maalu.ui.components.elevation
import java.math.BigDecimal
import app.maalu.ui.components.SummaryHue
import app.maalu.ui.components.FlatSummary
import app.maalu.data.shareOf
import app.maalu.data.heldByGroup
import app.maalu.ui.components.fadingEdges
import app.maalu.ui.components.SpringBar
import app.maalu.ui.components.fadeInOnAppear
import app.maalu.ui.components.springItem
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Add
import app.maalu.ui.components.ConfirmDialog
import androidx.compose.material3.IconButton
import androidx.compose.material.icons.outlined.Unarchive
import androidx.compose.material.icons.outlined.ExpandMore
import androidx.compose.material.icons.outlined.ExpandLess
import androidx.compose.material.icons.outlined.Archive
import androidx.compose.material.icons.outlined.Delete
import androidx.compose.material.icons.outlined.Edit
import app.maalu.ui.components.AlertDialog
import app.maalu.ui.components.PrimaryButton
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ExperimentalMaterial3ExpressiveApi
import androidx.compose.material3.ExtendedFloatingActionButton
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.Surface
import androidx.compose.material3.SnackbarDuration
import androidx.compose.material3.SnackbarResult
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.derivedStateOf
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
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import app.maalu.data.Account
import app.maalu.data.AccountSummary
import app.maalu.data.AccountTrend
import app.maalu.data.Api
import app.maalu.data.ApiResult
import app.maalu.data.CreditLimitGroups
import app.maalu.data.creditUsage
import app.maalu.data.formatMoney
import app.maalu.data.groupLabel
import app.maalu.ui.components.BankAvatar
import app.maalu.data.bankBrand
import app.maalu.ui.components.MoneyText
import app.maalu.ui.components.MorphTile
import app.maalu.ui.components.Sparkline
import app.maalu.ui.theme.ChartColors
import app.maalu.ui.theme.MoneyStyle
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.launch

private class AccountsData(
    val accounts: List<Account>, val summary: AccountSummary?, val trends: Map<String, List<String>>, val archived: List<Account> = emptyList(),
    val goals: List<Goal> = emptyList(),
)

private sealed interface Load {
    data object Loading : Load
    data class Loaded(val data: AccountsData) : Load
    data class Failed(val message: String) : Load
}

/**
 * Your accounts as a deck of parts: what you're worth with a row for each account, then one account a part (its line over 30 days, a few
 * facts and Open for its page), and the archived ones last. [startAt] is the account to open the deck on, the one just left. The bar's
 * "+" adds an account.
 */
@Composable
fun AccountsScreen(api: Api, onOpen: (Account) -> Unit, startAt: String? = null) {
    var attempt by remember { mutableIntStateOf(0) }
    var refreshing by remember { mutableStateOf(false) }
    var adding by remember { mutableStateOf(false) }
    var showArchived by androidx.compose.runtime.saveable.rememberSaveable { mutableStateOf(false) }
    var deletingArchived by remember { mutableStateOf<Account?>(null) }
    val snackbar = LocalSnackbar.current
    val scope = rememberCoroutineScope()
    val listState = rememberLazyListState()

    val state by produceState<Load>(Load.Loading, attempt) {
        if (!refreshing) value = Load.Loading
        value = coroutineScope {
            val accounts = async { api.get<List<Account>>("accounts") }
            val summary = async { api.get<AccountSummary>("accounts/summary") }
            val trends = async { api.get<List<AccountTrend>>("accounts/trends", mapOf("days" to "30")) }
            val archivedCall = async { api.get<List<Account>>("accounts", mapOf("archived" to "true")) }
            val goalsCall = async { api.get<List<Goal>>("goals") }
            when (val a = accounts.await()) {
                is ApiResult.Failed -> Load.Failed(a.message)
                is ApiResult.Ok -> Load.Loaded(
                    AccountsData(
                        a.data,
                        (summary.await() as? ApiResult.Ok)?.data,
                        // the trend lines are a nicety: without them the page is the same
                        (trends.await() as? ApiResult.Ok)?.data.orEmpty().associate { t -> t.accountId to t.balances },
                        (archivedCall.await() as? ApiResult.Ok)?.data.orEmpty(),
                        // a goal that follows an account is named on its part; without them the parts say how the balance moved
                        (goalsCall.await() as? ApiResult.Ok)?.data.orEmpty(),
                    ),
                )
            }
        }
        refreshing = false
    }

    Box(Modifier.fillMaxSize()) {
        when (val s = state) {
            Load.Loading -> Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) { CircularProgressIndicator() }
            is Load.Failed -> LoadFailed(s.message, onRetry = { attempt++ })
            is Load.Loaded -> PullToRefreshBox(isRefreshing = refreshing, onRefresh = { refreshing = true; attempt++ }, modifier = Modifier.fillMaxSize()) {
                AccountsDeck(
                    s.data, startAt, onOpen,
                    onUnarchive = { a ->
                        scope.launch {
                            when (val r = api.post("accounts/${a.id}/unarchive")) {
                                is ApiResult.Ok -> { attempt++; snackbar?.showSnackbar("\"${a.name}\" is back in use") }
                                is ApiResult.Failed -> snackbar?.showSnackbar(r.message.lines().first())
                            }
                        }
                    },
                    onDeleteArchived = { deletingArchived = it },
                )
            }
        }
        // the bar's "+" offers it first while this page is showing
        StageAdd("Account") { adding = true }
    }

    deletingArchived?.let { a ->
        ConfirmDialog(
            "Delete ${a.name}?",
            if (a.transactionCount > 0) "Its ${a.transactionCount} transactions stay in your history but lose this account. This can't be undone." else "This can't be undone.",
            "Delete", onDismiss = { deletingArchived = null },
            onConfirm = {
                deletingArchived = null
                scope.launch {
                    when (val r = api.delete("accounts/${a.id}")) {
                        is ApiResult.Ok -> { attempt++; snackbar?.showSnackbar("${a.name} deleted") }
                        is ApiResult.Failed -> snackbar?.showSnackbar(r.message.lines().first())
                    }
                }
            },
        )
    }
    val all = (state as? Load.Loaded)?.data?.accounts.orEmpty()
    if (adding) AccountFormScreen(api, all, null, onClose = { adding = false }, onSaved = { adding = false; attempt++; scope.launch { snackbar?.showSnackbar("Account added") } })
}

/** A part of the Accounts deck: what you're worth, one account, or the archived ones. */
private sealed interface AccountsPart {
    data object Worth : AccountsPart
    data class One(val account: Account) : AccountsPart
    data object Archived : AccountsPart
}

/**
 * Accounts as a deck of parts, like Home: what you're worth with a row for each account (a tap goes to its part), then one account a
 * part on its own light, and the archived accounts on a calm last page.
 */
@Composable
private fun AccountsDeck(data: AccountsData, startAt: String?, onOpen: (Account) -> Unit, onUnarchive: (Account) -> Unit, onDeleteArchived: (Account) -> Unit) {
    val base = data.summary?.currency
    val parts = buildList {
        // with one account the net worth part would only say it again
        if (data.summary != null && data.accounts.size > 1) add(AccountsPart.Worth)
        data.accounts.forEach { add(AccountsPart.One(it)) }
        if (data.archived.isNotEmpty()) add(AccountsPart.Archived)
    }
    if (parts.isEmpty()) {
        Text("No accounts yet. Add your first one with +.", Modifier.padding(start = 26.dp, end = 22.dp, top = LocalStageTop.current + 16.dp), style = MaterialTheme.typography.bodyLarge, color = MaterialTheme.colorScheme.onSurfaceVariant)
        return
    }
    val deck = rememberPagerState { parts.size }
    val scope = rememberCoroutineScope()
    fun pageOf(a: Account) = parts.indexOfFirst { it is AccountsPart.One && it.account.id == a.id }
    // back from an account's page, the deck opens on that account rather than at the start
    LaunchedEffect(Unit) { parts.indexOfFirst { it is AccountsPart.One && it.account.id == startAt }.takeIf { it > 0 }?.let { deck.scrollToPage(it) } }
    val glowOf: (Int) -> Glow? = { page ->
        when (val part = parts.getOrNull(page)) {
            AccountsPart.Worth -> worthGlow(data.summary?.total)
            is AccountsPart.One -> accountGlow(part.account)
            AccountsPart.Archived, null -> Glow(GlowFamily.Lime, GlowShape.Quiet)
        }
    }
    val keyOf: (Int) -> Any = { page ->
        when (val part = parts.getOrNull(page)) {
            AccountsPart.Worth -> "worth"
            is AccountsPart.One -> part.account.id
            AccountsPart.Archived -> "archived"
            null -> page
        }
    }
    PartDeck(parts.size, glowOf, deck = deck, key = keyOf) { page ->
        when (val part = parts[page]) {
            AccountsPart.Worth -> data.summary?.let { s -> WorthPart(s, data.accounts, data.goals.mapNotNull { it.account?.id }.toSet()) { a -> pageOf(a).takeIf { it >= 0 }?.let { scope.launch { deck.animateScrollToPage(it) } } } }
            is AccountsPart.One -> part.account.let { a -> AccountPart(a, base, data.trends[a.id], data.goals.firstOrNull { it.account?.id == a.id }) { onOpen(a) } }
            AccountsPart.Archived -> ArchivedPart(data.archived, onUnarchive, onDeleteArchived)
        }
    }
}

/**
 * An account's light: coral when it is overdrawn, a card is near its limit or a statement is overdue, amber for cash and what you owe,
 * the accent rising for savings, and quietly for the rest.
 */
internal fun accountGlow(a: Account, overdue: Boolean = false): Glow {
    val usage = creditUsage(a.balance, a.creditLimit)?.percent ?: 0
    return when {
        a.isOverdrawn() || usage >= 80 || overdue -> Glow(GlowFamily.Coral, GlowShape.Full)
        a.isLiability || a.group == "cash" -> Glow(GlowFamily.Amber, GlowShape.Rising)
        a.group == "savings" || a.group == "investments" -> Glow(GlowFamily.Lime, GlowShape.Rising)
        else -> Glow(GlowFamily.Lime, GlowShape.Quiet)
    }
}

/** Net worth's light: coral, full, when what you're worth is below nothing; lime, rising, otherwise. */
private fun worthGlow(total: String?): Glow =
    if ((total?.toBigDecimalOrNull() ?: BigDecimal.ZERO).signum() < 0) Glow(GlowFamily.Coral, GlowShape.Full) else Glow(GlowFamily.Lime, GlowShape.Rising)

/** What you're worth, with a row for each account and its balance; a row takes you to that account's part. */
@Composable
private fun WorthPart(s: AccountSummary, accounts: List<Account>, followed: Set<String>, onPick: (Account) -> Unit) {
    PartFrame("Net worth", netWorthSentence(s, accounts), "net worth, ${s.currency}", heroExact(s.total.toBigDecimalOrNull() ?: BigDecimal.ZERO), scrolls = true) {
        // the note's pill takes the part's own light so it belongs to the glow it sits on: pale with the dim ink in light mode, and in
        // dark the dim shade with white (5.6:1 on coral, 6.4:1 on lime), as the night shade read as a black blob on the glow
        val family = worthGlow(s.total).family
        val dark = darkStage()
        val pillFill = if (dark) family.dim else family.pale
        val pillInk = if (dark) Color.White else family.dim
        Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            accounts.forEach { a ->
                // a row says what it is left out of, so the rows and the totals can be squared; one not in net worth has its name and
                // balance dimmed, as it is not part of the figure under it. The note is a solid pill, not loose grey text: the row is
                // frosted, so loose text sat on the glow and faded where it was brightest
                val out = leftOutOf(a, followed)
                val faded = if (a.excludeFromStats) 0.5f else 1f
                Surface(
                    onClick = { onPick(a) }, shape = RoundedCornerShape(16.dp), color = frost(),
                    border = frostBorder(),
                    modifier = Modifier.fillMaxWidth().semantics { onClick(label = "Show ${a.name}") { onPick(a); true } },
                ) {
                    Row(Modifier.padding(horizontal = 16.dp, vertical = 11.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                        Column(Modifier.weight(1f)) {
                            Text(a.name, color = MaterialTheme.colorScheme.onSurface.copy(alpha = faded), style = MaterialTheme.typography.bodyLarge, maxLines = 1, overflow = TextOverflow.Ellipsis)
                            out?.let {
                                Surface(Modifier.padding(top = 4.dp), shape = CircleShape, color = pillFill, contentColor = pillInk) {
                                    Text(it, Modifier.padding(horizontal = 8.dp, vertical = 2.dp), style = MaterialTheme.typography.labelSmall, maxLines = 1, overflow = TextOverflow.Ellipsis)
                                }
                            }
                        }
                        MoneyText(
                            a.balance, a.currency, style = MaterialTheme.typography.bodyLarge.merge(MoneyStyle),
                            color = (if (a.isOverdrawn()) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.onSurface).copy(alpha = faded),
                        )
                    }
                }
            }
        }
    }
}

/**
 * One account: its bank and number above, what it holds and how it moved in a sentence, its 30-day line, up to three facts, Open for
 * its page, and the balance (or what is owed) as the figure.
 */
@Composable
private fun AccountPart(a: Account, base: String?, trend: List<String>?, goal: Goal?, onOpen: () -> Unit) {
    val bal = a.balance.toBigDecimalOrNull() ?: BigDecimal.ZERO
    PartFrame(
        null,
        accountPartSentence(a, base, trend, goal),
        "${if (a.owes()) "owed" else "balance"}, ${a.currency}",
        heroExact(if (a.owes()) bal.abs() else bal),
        above = { AccountLine(a, base) },
    ) {
        Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(20.dp)) {
            val points = trend?.mapNotNull { it.toDoubleOrNull() }.orEmpty()
            if (bal.signum() == 0 && a.transactionCount == 0) {
                Box(Modifier.fillMaxWidth().height(64.dp).clip(RoundedCornerShape(20.dp)).hatch(hatchInk()), contentAlignment = Alignment.Center) {
                    Text("Nothing yet", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            } else if (points.size >= 2) {
                LineChart(points, accountInk(a), Modifier.height(120.dp).semantics { contentDescription = "${a.name}'s balance over 30 days" })
            }
            FactsRow(accountFacts(a, base, trend, goal))
            PartPill("Open ${a.name}", onOpen)
        }
    }
}

/** An account's own colour for its line: coral when it is in trouble, amber for cash and what is owed, otherwise the accent. */
@Composable
internal fun accountInk(a: Account): Color = when (accountGlow(a).family) {
    GlowFamily.Coral -> MaterialTheme.colorScheme.error
    GlowFamily.Amber -> MaterialTheme.colorScheme.tertiary
    else -> MaterialTheme.colorScheme.primary
}

/**
 * The lines above an account: its bank's mark (or its initial), "BML · Bank account", and its number in full under that, as typed, in Iosevka. A tap on the
 * number copies it, as you'd give it to someone paying you.
 */
@Composable
internal fun AccountLine(a: Account, base: String?) {
    val number = a.accountNumber?.trim()?.takeIf { it.isNotEmpty() }
    val clipboard = LocalClipboard.current
    val snackbar = LocalSnackbar.current
    val scope = rememberCoroutineScope()
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        val brand = a.bank?.let(::bankBrand)
        if (brand != null) BankAvatar(brand)
        else Box(Modifier.size(36.dp).clip(CircleShape).background(MaterialTheme.colorScheme.surfaceContainerHighest), contentAlignment = Alignment.Center) {
            Text(a.name.firstOrNull()?.uppercase() ?: "?", style = MaterialTheme.typography.labelLargeEmphasized, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        Column(verticalArrangement = Arrangement.spacedBy(1.dp)) {
            Text(accountLine(a, base), style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 1, overflow = TextOverflow.Ellipsis)
            if (number != null) Row(
                Modifier.clip(RoundedCornerShape(8.dp)).clickable(onClickLabel = "Copy the account number") {
                    scope.launch {
                        clipboard.setClipEntry(ClipEntry(ClipData.newPlainText("Account number", number)))
                        snackbar?.showSnackbar("Account number copied")
                    }
                },
                verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                Text(number, style = TextStyle(fontFamily = Iosevka, fontWeight = FontWeight.Medium, fontSize = 17.sp, lineHeight = 22.sp))
                Icon(Icons.Outlined.ContentCopy, null, Modifier.size(16.dp), tint = MaterialTheme.colorScheme.onSurfaceVariant)
            }
            a.linkedBank?.takeIf { it.isNotBlank() }?.let { bank ->
                Surface(
                    Modifier.padding(top = 3.dp), shape = CircleShape,
                    color = MaterialTheme.colorScheme.secondaryContainer, contentColor = MaterialTheme.colorScheme.onSecondaryContainer,
                ) {
                    Text("Linked to ${bank.uppercase()}", Modifier.padding(horizontal = 8.dp, vertical = 2.dp), style = MaterialTheme.typography.labelSmall)
                }
            }
        }
    }
}

/** Small figures side by side, wrapping when they don't fit. */
@Composable
internal fun FactsRow(facts: List<Fact>) {
    if (facts.isEmpty()) return
    FlowRow(horizontalArrangement = Arrangement.spacedBy(28.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        facts.forEach { f ->
            Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                Text(f.label, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                Text(
                    f.value, style = MaterialTheme.typography.bodyLarge.merge(MoneyStyle), fontWeight = FontWeight.SemiBold,
                    color = when (f.tone) { FactTone.Good -> incomeInk(); FactTone.Bad -> MaterialTheme.colorScheme.error; FactTone.Plain -> MaterialTheme.colorScheme.onSurface },
                )
            }
        }
    }
}

/** The closed accounts, last: out of the totals and the pickers, history kept, with Unarchive and Delete. */
@Composable
private fun ArchivedPart(archived: List<Account>, onUnarchive: (Account) -> Unit, onDelete: (Account) -> Unit) {
    PartFrame(
        "Archived",
        "[${archived.size}] ${if (archived.size == 1) "account is" else "accounts are"} archived. They're left out of your totals and new transactions, and their history is kept.",
        scrolls = true,
    ) {
        Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            archived.forEach { a ->
                Surface(shape = RoundedCornerShape(20.dp), color = frost(), border = frostBorder()) {
                    Row(Modifier.fillMaxWidth().padding(start = 16.dp, top = 6.dp, bottom = 6.dp, end = 4.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                        Column(Modifier.weight(1f)) {
                            Text(a.name, style = MaterialTheme.typography.bodyLarge, fontWeight = FontWeight.Medium, maxLines = 1, overflow = TextOverflow.Ellipsis)
                            Text(listOfNotNull(groupLabel(a.group), a.bank).joinToString(" · "), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 1, overflow = TextOverflow.Ellipsis)
                        }
                        MoneyText(a.balance, a.currency, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        IconButton(onClick = { onUnarchive(a) }) { Icon(Icons.Outlined.Unarchive, "Unarchive ${a.name}") }
                        IconButton(onClick = { onDelete(a) }) { Icon(Icons.Outlined.Delete, "Delete ${a.name}") }
                    }
                }
            }
        }
    }
}
