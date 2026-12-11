@file:OptIn(androidx.compose.material3.ExperimentalMaterial3ExpressiveApi::class)

package app.maalu.ui.screens

import androidx.compose.material.icons.outlined.Refresh
import java.time.ZoneOffset
import java.time.Instant
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberDateRangePickerState
import androidx.compose.material3.DateRangePicker
import androidx.compose.material.icons.outlined.DateRange
import androidx.compose.material.icons.outlined.Close
import androidx.compose.runtime.produceState
import app.maalu.ui.components.glowDatePickerColors
import app.maalu.ui.components.DatePickerDialog
import app.maalu.data.MAX_RANGE_DAYS
import app.maalu.data.isUsableRange
import app.maalu.data.periodOf
import app.maalu.data.label
import app.maalu.data.Span
import app.maalu.R
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.graphics.luminance
import androidx.compose.ui.graphics.Color
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.Row
import androidx.compose.material.icons.outlined.Settings
import androidx.compose.ui.unit.IntOffset
import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.slideInVertically
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.AccountBalance
import androidx.compose.material.icons.outlined.GridView
import androidx.compose.material.icons.outlined.MoreHoriz
import androidx.compose.material.icons.outlined.ReceiptLong
import androidx.compose.material.icons.outlined.Savings
import androidx.compose.material.icons.automirrored.outlined.KeyboardArrowLeft
import androidx.compose.material.icons.automirrored.outlined.KeyboardArrowRight
import androidx.compose.material.icons.automirrored.outlined.ArrowBack
import androidx.compose.material.icons.outlined.Notifications
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.runtime.rememberCoroutineScope
import kotlinx.coroutines.launch
import androidx.compose.material3.ExperimentalMaterial3ExpressiveApi
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MediumFlexibleTopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.ui.input.nestedscroll.nestedScroll
import androidx.compose.runtime.mutableStateOf
import java.time.LocalDate
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.unit.dp
import app.maalu.data.Api
import app.maalu.data.ThemeMode
import app.maalu.data.toJson
import app.maalu.data.txFiltersFromJson
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow

/** Lets any screen show a message at the bottom (above the bar). */
val LocalSnackbar = androidx.compose.runtime.staticCompositionLocalOf<androidx.compose.material3.SnackbarHostState?> { null }

private data class Tab(val label: String, val icon: ImageVector)

// The bottom bar keeps the four places used all the time; everything else is under More.
private val Tabs = listOf(
    Tab("Dashboard", Icons.Outlined.GridView),
    Tab("Transactions", Icons.Outlined.ReceiptLong),
    Tab("Accounts", Icons.Outlined.AccountBalance),
    Tab("Budget", Icons.Outlined.Savings),
    Tab("More", Icons.Outlined.MoreHoriz),
)

private const val DASHBOARD = 0
private const val TRANSACTIONS = 1
private const val ACCOUNTS = 2
private const val BUDGET = 3
private const val MORE = 4

/**
 * The signed-in frame: a top app bar that holds the screen's name and collapses as the content scrolls, and the bottom bar
 * with the four everyday places and More, which lists every other destination.
 */
@OptIn(ExperimentalMaterial3Api::class, ExperimentalMaterial3ExpressiveApi::class)
@Composable
fun Shell(api: Api, themeMode: ThemeMode, onThemeMode: (ThemeMode) -> Unit, onSignOut: () -> Unit) {
    var selected by rememberSaveable { mutableIntStateOf(0) }
    // a destination opened from More (or from inside another screen), or null while a tab is showing
    var route by rememberSaveable { mutableStateOf<String?>(null) }
    val destination = destinationById(route)
    // the guide open in Docs (its slug), so the top bar can offer a way back to the list
    var docSlug by rememberSaveable { mutableStateOf<String?>(null) }
    // filters the Transactions tab should open with (as JSON, to be saveable); used once
    var txSeed by rememberSaveable { mutableStateOf<String?>(null) }
    // an account's own page (its id and name), opened from the Accounts tab
    var openAccountId by rememberSaveable { mutableStateOf<String?>(null) }
    var openAccountName by rememberSaveable { mutableStateOf("") }
    val scope = rememberCoroutineScope()
    // back from a destination returns to the tab you were on
    androidx.activity.compose.BackHandler(enabled = destination != null) { route = null }
    androidx.activity.compose.BackHandler(enabled = destination == null && openAccountId != null) { openAccountId = null }
    // a day in the budget period on screen lives here so the app bar can move it for the Dashboard, the Budget and the
    // Categories; null is today
    var day by rememberSaveable { mutableStateOf<String?>(null) }
    // the Dashboard's custom range, "from,to"; null steps through periods
    var range by rememberSaveable { mutableStateOf<String?>(null) }
    var pickingRange by remember { mutableStateOf(false) }
    // bumped when the day periods start on changes, so the app bar asks again
    var periodTick by remember { mutableIntStateOf(0) }
    val on = day ?: LocalDate.now().toString()
    val custom = range?.split(",")?.let { Span(LocalDate.parse(it[0]), LocalDate.parse(it[1])) }
    val scroll = TopAppBarDefaults.exitUntilCollapsedScrollBehavior()
    val snackbar = remember { androidx.compose.material3.SnackbarHostState() }
    // the person's own: the short-numbers setting, and the name (changed in Settings) that the Dashboard greets them with
    var name by rememberSaveable { mutableStateOf<String?>(null) }
    androidx.compose.runtime.LaunchedEffect(route, selected) {
        (api.get<app.maalu.data.UserMe>("users/me") as? app.maalu.data.ApiResult.Ok)?.let { app.maalu.data.NumberPrefs.short = it.data.compactNumbers; name = it.data.name }
    }
    // the bell's count: asked again whenever the screen changes and after the notifications page changes something
    var unread by remember { mutableIntStateOf(0) }
    var pending by remember { mutableIntStateOf(0) }
    var bellTick by remember { mutableIntStateOf(0) }
    androidx.compose.runtime.LaunchedEffect(route, selected, bellTick) {
        (api.get<app.maalu.data.UnreadCount>("notifications/unread-count") as? app.maalu.data.ApiResult.Ok)?.let { unread = it.data.count }
        val splits = (api.get<app.maalu.data.SplitCount>("salary-split-tasks/count") as? app.maalu.data.ApiResult.Ok)?.data?.count ?: 0
        val approvals = (api.get<app.maalu.data.SplitCount>("approvals/count") as? app.maalu.data.ApiResult.Ok)?.data?.count ?: 0
        pending = splits + approvals
    }
    // opening a screen from inside another (a notification, a link in a guide)
    val openTarget: (app.maalu.data.Target) -> Unit = { target ->
        when (target) {
            is app.maalu.data.Target.Route -> route = target.id
            is app.maalu.data.Target.Tab -> { selected = target.index; route = null }
            is app.maalu.data.Target.Account -> scope.launch {
                val name = (api.get<app.maalu.data.Account>("accounts/${target.id}") as? app.maalu.data.ApiResult.Ok)?.data?.name ?: "Account"
                openAccountId = target.id; openAccountName = name; selected = ACCOUNTS; route = null
            }
        }
    }
    val onTab = destination == null
    val onAccountPage = onTab && selected == ACCOUNTS && openAccountId != null
    val onGuide = destination?.id == "docs" && docSlug != null
    // leaving Docs closes the guide, so coming back starts at the list
    androidx.compose.runtime.LaunchedEffect(route) { if (route != "docs") docSlug = null }
    val monthly = (onTab && !onAccountPage && (selected == DASHBOARD || selected == BUDGET)) || destination?.id == "categories"
    val onDashboard = onTab && selected == DASHBOARD
    // the days of the period on screen, kept with what was asked so an answer for another day is never used
    val periodKey = "$on|$periodTick"
    val asked by produceState<Pair<String, Span?>?>(null, on, route, selected, periodTick) {
        if (!monthly) return@produceState
        value = periodKey to api.periodOf(LocalDate.parse(on))
    }
    // null until the server has answered for this day, so the arrows never step from the period before
    val answer = asked?.takeIf { it.first == periodKey }
    val period = answer?.second
    val periodFailed = answer != null && period == null
        androidx.compose.runtime.CompositionLocalProvider(LocalSnackbar provides snackbar) { Scaffold(
            // clear, so the backdrop shows through the page and its top bar
            containerColor = androidx.compose.ui.graphics.Color.Transparent,
            contentColor = MaterialTheme.colorScheme.onSurface,
            snackbarHost = { androidx.compose.material3.SnackbarHost(snackbar) },
            modifier = Modifier.nestedScroll(scroll.nestedScrollConnection),
            topBar = {
                MediumFlexibleTopAppBar(
                    title = {
                        val title = destination?.label ?: if (onAccountPage) openAccountName else if (selected == DASHBOARD) app.maalu.data.dashboardTitle(name) else Tabs[selected].label
                        if (onTab && selected == MORE) Brand()
                        else Text(title, maxLines = 1, overflow = androidx.compose.ui.text.style.TextOverflow.Ellipsis)
                    },
                    navigationIcon = {
                        // only a screen opened on top of a tab has somewhere to go back to
                        if (onGuide) IconButton(onClick = { docSlug = null }) { Icon(Icons.AutoMirrored.Outlined.ArrowBack, "Back to the guides") }
                        else if (onAccountPage) IconButton(onClick = { openAccountId = null }) { Icon(Icons.AutoMirrored.Outlined.ArrowBack, "Back to accounts") }
                        else if (!onTab) IconButton(onClick = { route = null }) { Icon(Icons.AutoMirrored.Outlined.ArrowBack, "Back") }
                    },
                    subtitle = if (monthly) ({
                        val range = custom?.takeIf { onDashboard }
                        Text(range?.label(withYear = true) ?: period?.label() ?: if (periodFailed) "Period unavailable" else "…")
                    }) else null,
                    actions = {
                        if (onTab && selected == MORE) IconButton(onClick = { route = "settings" }) { Icon(Icons.Outlined.Settings, "Settings") }
                        if (onDashboard && custom != null) IconButton(onClick = { range = null }) {
                            Icon(Icons.Outlined.Close, "Back to periods")
                        }
                        if (onDashboard) IconButton(onClick = { pickingRange = true }) {
                            Icon(Icons.Outlined.DateRange, "Choose a custom range")
                        }
                        val stepping = monthly && !(onDashboard && custom != null)
                        if (stepping && periodFailed) IconButton(onClick = { periodTick++ }) {
                            Icon(Icons.Outlined.Refresh, "Try loading the period again")
                        }
                        if (stepping && !periodFailed) {
                            IconButton(enabled = period != null, onClick = { period?.let { day = it.from.minusDays(1).toString() } }) {
                                Icon(Icons.AutoMirrored.Outlined.KeyboardArrowLeft, "Previous period")
                            }
                            IconButton(enabled = period != null, onClick = { period?.let { day = it.to.plusDays(1).toString() } }) {
                                Icon(Icons.AutoMirrored.Outlined.KeyboardArrowRight, "Next period")
                            }
                        }
                        IconButton(onClick = { route = "notifications" }) {
                            androidx.compose.material3.BadgedBox(badge = {
                                if (unread > 0) androidx.compose.material3.Badge { Text(app.maalu.data.badgeText(unread)) }
                            }) { Icon(Icons.Outlined.Notifications, if (unread > 0) "Notifications, $unread unread" else "Notifications") }
                        }
                    },
                    scrollBehavior = scroll,
                    colors = TopAppBarDefaults.topAppBarColors(containerColor = androidx.compose.ui.graphics.Color.Transparent, scrolledContainerColor = androidx.compose.ui.graphics.Color.Transparent),
                )
            },
            bottomBar = {
                NavigationBar {
                    Tabs.forEachIndexed { i, tab ->
                        NavigationBarItem(
                            // More stays lit on a screen opened from it; one opened from another tab lights nothing
                            selected = selected == i && (onTab || i == MORE),
                            // choosing the Accounts tab again from an account's page goes back to the list
                            onClick = { if (i == ACCOUNTS) openAccountId = null; selected = i; route = null },
                            icon = {
                                androidx.compose.material3.BadgedBox(badge = {
                                    if (i == MORE && pending > 0) androidx.compose.material3.Badge { Text(app.maalu.data.badgeText(pending)) }
                                }) { Icon(tab.icon, contentDescription = if (i == MORE && pending > 0) "$pending waiting" else null) }
                            },
                            // one line: "Transactions" wrapped at 360dp wide at the default size
                            label = { Text(tab.label, style = MaterialTheme.typography.labelSmall, maxLines = 1, softWrap = false) },
                            // the chosen tab is the accent's one loud moment in the bar
                            colors = androidx.compose.material3.NavigationBarItemDefaults.colors(
                                indicatorColor = MaterialTheme.colorScheme.primary,
                                selectedIconColor = MaterialTheme.colorScheme.onPrimary,
                            ),
                        )
                    }
                }
            },
        ) { padding ->
            Box(Modifier.fillMaxSize().padding(padding)) {
                val motion = MaterialTheme.motionScheme
                // the key is what is on screen: the outgoing screen keeps its own, so it fades out as itself
                AnimatedContent(
                    targetState = Triple(route, selected, openAccountId),
                    transitionSpec = {
                        (fadeIn(motion.defaultEffectsSpec<Float>()) + slideInVertically(motion.defaultSpatialSpec<IntOffset>()) { it / 24 }) togetherWith
                            fadeOut(motion.fastEffectsSpec<Float>())
                    },
                    label = "screen",
                ) { (r, tab, acct) ->
                val dest = destinationById(r)
                    if (dest != null) when (dest.id) {
                        "categories" -> CategoriesScreen(api, on, onOpenTransactions = { txSeed = it.toJson(); selected = TRANSACTIONS; route = null })
                        "tags" -> TagsScreen(api)
                        "vendors" -> VendorsScreen(api)
                        "subscriptions" -> SubscriptionsScreen(api)
                        "settings" -> SettingsScreen(api, onPeriodsChanged = { periodTick++ })
                        "pending" -> PendingScreen(api, onChanged = { bellTick++ })
                        "trash" -> TrashScreen(api)
                        "groups" -> GroupsScreen(api)
                        "net-worth" -> NetWorthScreen(api)
                        "compare" -> CompareScreen(api)
                        "trends" -> TrendsScreen(api)
                        "places" -> PlacesScreen(api)
                        "templates" -> TemplatesScreen(api)
                        "notifications" -> NotificationsScreen(api, onChanged = { bellTick++ }, onOpen = openTarget)
                        "docs" -> DocsScreen(slug = docSlug, onSlug = { docSlug = it }, onOpenApp = openTarget)
                        "plan" -> PlanScreen(api, onOpenAccount = { id, name -> openAccountId = id; openAccountName = name; selected = ACCOUNTS; route = null })
                    }
                    else when (tab) {
                        DASHBOARD -> DashboardScreen(api, on, custom, onOpenPlan = { route = "plan" }, onOpenTransactions = { selected = TRANSACTIONS })
                        TRANSACTIONS -> TransactionsScreen(api, initial = txSeed?.let(::txFiltersFromJson), onInitialUsed = { txSeed = null })
                        ACCOUNTS -> {
                            val id = acct
                            if (id == null) AccountsScreen(api, onOpen = { openAccountId = it.id; openAccountName = it.name })
                            else AccountDetailScreen(api, id, onBack = { openAccountId = null })
                        }
                        BUDGET -> BudgetScreen(api, on, onPeriodsChanged = { periodTick++ })
                        MORE -> MoreScreen(themeMode, onThemeMode, onOpen = { route = it.id }, onSignOut = onSignOut, badges = mapOf("pending" to pending))
                    }
                }
            }
        }
        }
    if (pickingRange) RangeDialog(
        onDismiss = { pickingRange = false },
        onPick = { picked ->
            pickingRange = false
            if (picked.isUsableRange()) range = "${picked.from},${picked.to}"
            else scope.launch { snackbar.showSnackbar("Pick at most $MAX_RANGE_DAYS days") }
        },
    )
}

/** Two dates for the Dashboard to show instead of a budget period. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun RangeDialog(onDismiss: () -> Unit, onPick: (Span) -> Unit) {
    val state = rememberDateRangePickerState()
    fun date(ms: Long) = Instant.ofEpochMilli(ms).atZone(ZoneOffset.UTC).toLocalDate()
    DatePickerDialog(
        onDismissRequest = onDismiss,
        confirmButton = {
            TextButton(
                shapes = ButtonDefaults.shapes(), enabled = state.selectedStartDateMillis != null,
                onClick = {
                    state.selectedStartDateMillis?.let { from -> onPick(Span(date(from), date(state.selectedEndDateMillis ?: from))) }
                },
            ) { Text("OK") }
        },
        dismissButton = { TextButton(shapes = ButtonDefaults.shapes(), onClick = onDismiss) { Text("Cancel") } },
    ) { DateRangePicker(state, modifier = Modifier.weight(1f, fill = false), colors = glowDatePickerColors()) }
}

/** The mark and name, heading the More tab. */
@Composable
private fun Brand() {
    // its own navy in light mode, the icon's pale blue in dark, where navy would vanish
    val dark = MaterialTheme.colorScheme.surface.luminance() < 0.5f
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
        Icon(painterResource(R.drawable.maalu_mark), null, Modifier.size(36.dp), tint = if (dark) Color(0xFFDFF3FB) else Color(0xFF001D4A))
        Text("Maalu")
    }
}
