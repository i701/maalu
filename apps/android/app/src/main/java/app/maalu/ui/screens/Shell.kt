@file:OptIn(androidx.compose.material3.ExperimentalMaterial3ExpressiveApi::class)

package app.maalu.ui.screens

import androidx.compose.foundation.layout.imePadding
import app.maalu.ui.components.LocalStageLeads
import app.maalu.ui.components.StageLeads
import app.maalu.ui.components.StageHeader
import app.maalu.ui.components.LocalStageTop
import app.maalu.ui.components.StageTop
import app.maalu.ui.components.StageInset
import app.maalu.ui.components.LocalPeriod
import app.maalu.ui.components.PageName
import app.maalu.ui.components.PeriodControls
import app.maalu.ui.components.LocalStageAdds
import app.maalu.ui.components.LocalStagePage
import app.maalu.ui.components.LocalStageTasks
import app.maalu.ui.components.LocalStageSheets
import androidx.compose.ui.input.pointer.pointerInput
import app.maalu.ui.components.StageSheets
import app.maalu.ui.components.StageTasks
import app.maalu.ui.components.PageAdd
import app.maalu.ui.components.StageAdds
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import app.maalu.ui.components.StageBarSpace
import androidx.compose.material.icons.outlined.Refresh
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.layout.height
import androidx.compose.ui.draw.alpha
import kotlinx.coroutines.flow.drop
import app.maalu.ui.components.LocalStageGlow
import app.maalu.ui.components.Glow
import app.maalu.ui.components.GlowFamily
import app.maalu.ui.components.GlowShape
import app.maalu.ui.components.SectionDial
import app.maalu.ui.components.Stage
import app.maalu.ui.components.StageBar
import java.time.ZoneOffset
import java.time.Instant
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberDateRangePickerState
import androidx.compose.material3.DateRangePicker
import androidx.compose.material.icons.outlined.DateRange
import androidx.compose.material.icons.outlined.Close
import androidx.compose.runtime.LaunchedEffect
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
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.material.icons.Icons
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

/** How a page hands a transaction to the stage to be edited there, with Cancel and Save on the bar; null off the stage. */
val LocalStageEdit = androidx.compose.runtime.staticCompositionLocalOf<((app.maalu.data.Transaction, onSaved: () -> Unit) -> Unit)?> { null }

/** The four everyday places, side by side on the stage in the dial's order, and their names on the dial. Everything else is under Settings. */
private val Sections = listOf(ACCOUNTS, DASHBOARD, TRANSACTIONS, BUDGET)
private val SectionNames = listOf("Accounts", "Home", "Transactions", "Budget")

private const val DASHBOARD = 0
private const val TRANSACTIONS = 1
private const val ACCOUNTS = 2
private const val BUDGET = 3
private const val MORE = 4

/**
 * The signed-in frame: a top app bar that holds the screen's name and collapses as the content scrolls, the stage the four everyday
 * places are swiped across, their names on a dial under it, and the bar anchored to the bottom: Settings and every other page, Home,
 * and Add.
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
    // a limit or goal opened from Budget, named on the dial with Back on the bar, as an account is
    var openBudget by rememberSaveable { mutableStateOf<String?>(null) }
    var openBudgetName by rememberSaveable { mutableStateOf("") }
    // the account last opened, so back on Accounts the deck shows that account rather than the start
    var lastAccountId by rememberSaveable { mutableStateOf<String?>(null) }
    LaunchedEffect(openAccountId) { openAccountId?.let { lastAccountId = it } }
    val scope = rememberCoroutineScope()
    // back from a destination returns to the tab you were on
    androidx.activity.compose.BackHandler(enabled = destination != null) { route = null }
    androidx.activity.compose.BackHandler(enabled = destination == null && openAccountId != null) { openAccountId = null }
    androidx.activity.compose.BackHandler(enabled = destination == null && openBudget != null) { openBudget = null }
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
    val snackbar = remember { androidx.compose.material3.SnackbarHostState() }
    // the everyday sections side by side on the stage; Home starts in the middle
    val pager = rememberPagerState(initialPage = Sections.indexOf(selected).coerceAtLeast(0)) { Sections.size }
    // the More sheet (every other page and Settings) is open
    var moreOpen by remember { mutableStateOf(false) }
    // the bar has grown up into the add options
    var adderOpen by remember { mutableStateOf(false) }
    // after the routes, so it is asked first: back folds the grown bar before it leaves a page
    androidx.activity.compose.BackHandler(enabled = adderOpen) { adderOpen = false }
    // the kind of transaction being added from the bar, or null
    var adding by remember { mutableStateOf<String?>(null) }
    // the transaction being edited on the stage, handed over by a page's transaction sheet
    var editingTx by remember { mutableStateOf<app.maalu.data.Transaction?>(null) }
    // what the page the edit came from does after a save: it reloads its own data and keeps its search, filters and day
    var editSaved by remember { mutableStateOf<(() -> Unit)?>(null) }
    // what the stage's form is doing: editing a transaction, or adding one of a type from the bar
    val stageForm: Any? = editingTx ?: adding
    // bumped after the bar adds something, so the sections load again
    var added by remember { mutableIntStateOf(0) }
    // what each page on the stage offers first under "+"
    val adds = remember { StageAdds() }
    val leads = remember { StageLeads() }
    // the task a page is in the middle of (arranging Home), which holds the bar while it lasts
    val tasks = remember { StageTasks() }
    val task = tasks.current
    // a form a page has put on the stage (a limit, an account, a duplicate), drawn over the page like the bar's own
    val sheets = remember { StageSheets() }
    val sheet = sheets.current
    // whether there is any account yet (null until known): without one, "+" suggests adding it first
    var hasAccounts by remember { mutableStateOf<Boolean?>(null) }
    var firstAccount by remember { mutableStateOf(false) }
    // the gradient each section's page asks for (Home's part on screen, Accounts' group, an account's part), in place of the section's own
    val pageGlows = remember { androidx.compose.runtime.mutableStateMapOf<Any, Glow?>() }
    // the person's own: the short-numbers setting, and the name (changed in Settings) that the Dashboard greets them with
    var name by rememberSaveable { mutableStateOf<String?>(null) }
    androidx.compose.runtime.LaunchedEffect(route, selected, added) {
        (api.get<List<app.maalu.data.Account>>("accounts") as? app.maalu.data.ApiResult.Ok)?.let { hasAccounts = it.data.isNotEmpty() }
    }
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
    val onBudgetPage = onTab && selected == BUDGET && openBudget != null
    val onGuide = destination?.id == "docs" && docSlug != null
    // leaving Docs closes the guide, so coming back starts at the list
    androidx.compose.runtime.LaunchedEffect(route) { if (route != "docs") docSlug = null }
    val monthly = (onTab && !onAccountPage && (selected == DASHBOARD || selected == BUDGET)) || destination?.id == "categories"
    val onDashboard = onTab && selected == DASHBOARD
    // a swipe picks the section; a section picked any other way (the dial, Home, a link) swipes to it
    androidx.compose.runtime.LaunchedEffect(pager.settledPage) { if (onTab && selected in Sections) selected = Sections[pager.settledPage] }
    androidx.compose.runtime.LaunchedEffect(selected) {
        Sections.indexOf(selected).takeIf { it >= 0 && it != pager.currentPage }?.let { pager.animateScrollToPage(it) }
    }
    // a tick as each swipe lands
    val haptic = androidx.compose.ui.platform.LocalHapticFeedback.current
    androidx.compose.runtime.LaunchedEffect(pager) {
        androidx.compose.runtime.snapshotFlow { pager.settledPage }.drop(1).collect {
            haptic.performHapticFeedback(androidx.compose.ui.hapticfeedback.HapticFeedbackType.SegmentTick)
        }
    }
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
    // what the period pill in the stage's header shows and does on Home, Budget and Categories (the frame has no top bar)
    val periodControls = PeriodControls(
        label = period?.label() ?: "…",
        rangeLabel = custom?.label(withYear = true),
        ready = period != null,
        failed = periodFailed,
        previous = { period?.let { day = it.from.minusDays(1).toString() } },
        next = { period?.let { day = it.to.plusDays(1).toString() } },
        retry = { periodTick++ },
        pickRange = { pickingRange = true },
        clearRange = { range = null },
    )
    // with no top bar, a page that is not one of the dial's sections is named where the dial sits, and the bar's left button goes back
    val pageName: String? = when {
        task != null -> task.title
        destination != null -> destination.label
        onAccountPage -> openAccountName
        onBudgetPage -> openBudgetName
        selected == MORE -> "More"
        else -> null
    }
    val back: (() -> Unit)? = when {
        onGuide -> ({ docSlug = null })
        destination != null -> ({ route = null })
        onAccountPage -> ({ openAccountId = null })
        onBudgetPage -> ({ openBudget = null })
        selected == MORE -> ({ selected = DASHBOARD })
        else -> null
    }
        androidx.compose.runtime.CompositionLocalProvider(LocalSnackbar provides snackbar, LocalStageAdds provides adds, LocalStageTasks provides tasks, LocalStageSheets provides sheets, LocalPeriod provides periodControls, LocalStageEdit provides { t, saved -> editSaved = saved; editingTx = t }, LocalStageLeads provides leads) { Box(Modifier.fillMaxSize()) { Scaffold(
            // clear, so the backdrop shows through the page and its top bar
            containerColor = androidx.compose.ui.graphics.Color.Transparent,
            contentColor = MaterialTheme.colorScheme.onSurface,
            // lifted with the keyboard, as the bar is, so a form's message is not hidden behind it while typing
            snackbarHost = { androidx.compose.material3.SnackbarHost(snackbar, Modifier.imePadding()) },
            bottomBar = {
                Column {
                    AnimatedContent(pageName, label = "dial or page name") { shown ->
                        if (shown != null) PageName(shown)
                        else SectionDial(
                            SectionNames,
                            at = pager.currentPage,
                            lit = onTab && selected in Sections,
                            onPick = { i -> route = null; selected = Sections[i] },
                        )
                    }
                    // the bar itself floats over the frame (below), so growing it never moves the stage
                    StageBarSpace()
                }
            },
        ) { padding ->
            // each section's gradient, from the design system's recipes: one family each
            // a form takes the quiet lime unless it asks for its own: the page's coral or amber speaks of its money, not of the form,
            // and the lime Save button would sit on it
            val glow = sheet?.let { it.glow ?: TransactionsGlow } ?: when {
                // a transaction's form keeps Transactions' own light, whatever its type, so adding one doesn't change the colour
                stageForm != null -> TransactionsGlow
                !onTab || selected !in Sections -> Glow(GlowFamily.Lime, GlowShape.Quiet)
                else -> pageGlows[selected] ?: when (selected) {
                    DASHBOARD -> Glow(GlowFamily.Lime, GlowShape.Rising)
                    BUDGET -> Glow(GlowFamily.Amber, GlowShape.Rising)
                    else -> TransactionsGlow
                }
            }
            
            Stage(
                glow,
                Modifier.fillMaxSize().padding(padding).padding(start = 10.dp, end = 10.dp, bottom = 4.dp),
            ) {
                // the header floats over the sections, so they scroll up under it to the stage's own edge; [StageTop] is the room a
                // page leaves for it (pages from More and the forms on the stage are simply set below it)
                Box(Modifier.fillMaxSize()) {
                androidx.compose.runtime.CompositionLocalProvider(LocalStageTop provides StageTop) {
                Box(Modifier.fillMaxSize()) {
                val motion = MaterialTheme.motionScheme
                // the form being added from the bar lies over the page, which stays as it was underneath for when it is cancelled
                val covered = stageForm != null || sheet != null
                val hidden by androidx.compose.animation.core.animateFloatAsState(if (covered) 0f else 1f, motion.defaultEffectsSpec(), label = "page under the form")
                Box(Modifier.fillMaxSize().graphicsLayer { alpha = hidden }.then(if (covered) Modifier.clearAndSetSemantics {} else Modifier)) {
                // the key is what is on screen: the outgoing screen keeps its own, so it fades out as itself
                AnimatedContent(
                    // the sections are one screen, swiped across; a page from Settings, or More, replaces it
                    targetState = Pair(route, selected.takeUnless { it in Sections }),
                    transitionSpec = {
                        (fadeIn(motion.defaultEffectsSpec<Float>()) + slideInVertically(motion.defaultSpatialSpec<IntOffset>()) { it / 24 }) togetherWith
                            fadeOut(motion.fastEffectsSpec<Float>())
                    },
                    label = "screen",
                ) { (r, tab) ->
                val dest = destinationById(r)
                    // keyed on what the bar has added, like the sections below, so a page from More shows a save at once
                    if (dest != null) Box(Modifier.padding(top = StageTop)) { androidx.compose.runtime.key(added) { androidx.compose.runtime.CompositionLocalProvider(LocalStagePage provides dest.id) { when (dest.id) {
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
                    } } } }
                    else if (tab == null) androidx.compose.runtime.key(added) {
                        HorizontalPager(pager, Modifier.fillMaxSize(), key = { Sections[it] }, userScrollEnabled = task == null) { page ->
                            androidx.compose.runtime.CompositionLocalProvider(LocalStagePage provides Sections[page], LocalStageGlow provides { g -> pageGlows[Sections[page]] = g }) { when (Sections[page]) {
                                DASHBOARD -> DashboardScreen(api, on, custom, greeting = app.maalu.data.dashboardTitle(name), onOpenPlan = { route = "plan" }, onOpenTransactions = { selected = TRANSACTIONS })
                                TRANSACTIONS -> TransactionsScreen(api, initial = txSeed?.let(::txFiltersFromJson), onInitialUsed = { txSeed = null })
                                ACCOUNTS -> AnimatedContent(openAccountId, label = "account") { id ->
                                    if (id == null) AccountsScreen(api, onOpen = { openAccountId = it.id; openAccountName = it.name }, startAt = lastAccountId)
                                    else AccountDetailScreen(api, id, onBack = { openAccountId = null })
                                }
                                BUDGET -> BudgetScreen(
                                    api, on, onPeriodsChanged = { periodTick++ },
                                    open = openBudget, onOpen = { key, name -> openBudget = key; openBudgetName = name }, onBack = { openBudget = null },
                                    onShowTransactions = { txSeed = it.toJson(); selected = TRANSACTIONS },
                                )
                            } }
                        }
                    }
                    else Box(Modifier.padding(top = StageTop)) { MoreScreen(themeMode, onThemeMode, onOpen = { route = it.id }, onSignOut = onSignOut, badges = mapOf("pending" to pending)) }
                }
                }
                Box(Modifier.padding(top = StageTop)) { AnimatedContent(
                    stageForm,
                    transitionSpec = {
                        (fadeIn(motion.defaultEffectsSpec<Float>()) + slideInVertically(motion.defaultSpatialSpec<IntOffset>()) { it / 24 }) togetherWith
                            fadeOut(motion.fastEffectsSpec<Float>())
                    },
                    label = "stage form",
                ) { form ->
                    if (form is app.maalu.data.Transaction) AddTransactionScreen(
                        api, editing = form, onClose = { editingTx = null; editSaved = null },
                        // not added++, which would rebuild the sections and lose the search, filters and day the edit came from
                        onSaved = { editingTx = null; editSaved?.invoke(); editSaved = null; scope.launch { snackbar.showSnackbar("Changes saved") } },
                        onStage = true,
                        // the outgoing form, fading after Cancel or Save, is no longer the one being edited
                        active = form == editingTx,
                    )
                    else if (form is String) AddTransactionScreen(
                        api, onClose = { adding = null }, initial = app.maalu.data.AddForm(type = form),
                        onSaved = { adding = null; added++; scope.launch { snackbar.showSnackbar("Transaction added") } },
                        // "Save and add another" keeps the form and refreshes what is under it
                        onAdded = { added++ },
                        onStage = true,
                        // the outgoing form, fading after Cancel or Save, is no longer the one being added
                        active = form == adding,
                    )
                } }
                // a page's forms, over everything else on the stage; the page that opened one stays composed under it and holds the bar.
                // Every open form stays composed, the newest on top: a form opened from inside another is composed in that one's
                // content, so drawing only the newest would take its parent away, and the new form with it
                Box(Modifier.padding(top = StageTop)) {
                    sheets.stack.forEach { s ->
                        androidx.compose.runtime.key(s) {
                            val top = s === sheet
                            val shown = remember { androidx.compose.animation.core.Animatable(0f) }
                            LaunchedEffect(top) { shown.animateTo(if (top) 1f else 0f, motion.defaultEffectsSpec()) }
                            // the top one takes every touch with an empty handler, so none reach a form or the page underneath
                            Box(Modifier.fillMaxSize().graphicsLayer { alpha = shown.value }.then(if (top) Modifier.pointerInput(Unit) {} else Modifier.clearAndSetSemantics {})) {
                                s.content()
                            }
                        }
                    }
                }
                }
                }
                // a task keeps to its page: no period to step through under it
                // the section on screen may put its own control there (Transactions' search); a task keeps the row empty
                val lead = if (task == null && destination == null && selected in Sections) Sections.getOrNull(pager.currentPage)?.let { leads.byPage[it] } else null
                StageHeader(period = monthly && task == null, home = onDashboard, unread = unread, onBell = { route = "notifications" }, bell = task == null, modifier = Modifier.padding(top = StageInset), lead = lead)
                }
            }
            
        }
        // the grown bar dims what is behind it; a tap there folds it
        androidx.compose.animation.AnimatedVisibility(adderOpen, enter = fadeIn(), exit = fadeOut()) {
            Box(
                Modifier.fillMaxSize().background(MaterialTheme.colorScheme.scrim.copy(alpha = 0.4f))
                    .clickable(interactionSource = null, indication = null, onClickLabel = "Cancel adding") { adderOpen = false },
            )
        }
        // "+" leads with the page's own thing, or with a first account while there is none (a transaction needs one)
        val page: Any? = destination?.id ?: Sections.getOrNull(pager.currentPage)?.takeIf { selected in Sections }
        // with no account yet, a first one leads (transactions need it), but the page keeps its own Add, which may need none;
        // on Accounts the page's own Add is that same account, so it is not offered twice
        val own = page?.let { adds.byPage[it] }.orEmpty()
        val leads = if (hasAccounts == false) listOf(PageAdd("Your first account", "Transactions need one") { firstAccount = true }) + own.takeIf { page != ACCOUNTS }.orEmpty()
            else own
        StageBar(
            adding = adderOpen,
            onMore = { moreOpen = true },
            onHome = { adderOpen = false; route = null; selected = DASHBOARD },
            onAdd = { adderOpen = true },
            onCancel = { adderOpen = false },
            waiting = pending,
            modifier = Modifier.align(Alignment.BottomCenter),
            back = back,
            task = task,
        ) { AddPanel(leads, onLead = { adderOpen = false; it.open() }, onPick = { type -> adderOpen = false; adding = type }) }
        // inside the stage's locals, so the first account is added on the stage too
        if (firstAccount) AccountFormScreen(api, emptyList(), null, onClose = { firstAccount = false }, onSaved = {
            firstAccount = false; added++; scope.launch { snackbar.showSnackbar("Account added") }
        })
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
    // the page's own tone, so the white (in dark, green-charcoal) tiles stand off the drawer
    if (moreOpen) androidx.compose.material3.ModalBottomSheet(onDismissRequest = { moreOpen = false }, containerColor = MaterialTheme.colorScheme.surface) {
        Column {
            Row(Modifier.padding(start = 20.dp, end = 16.dp, bottom = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                Text("More", Modifier.weight(1f), style = MaterialTheme.typography.headlineSmall)
                androidx.compose.material3.FilledTonalButton(
                    onClick = { moreOpen = false; route = "settings" }, shapes = ButtonDefaults.shapes(),
                    // Venom, like the chosen theme segment beside it
                    colors = ButtonDefaults.filledTonalButtonColors(containerColor = app.maalu.ui.theme.Lime, contentColor = app.maalu.ui.theme.OnLime),
                ) {
                    Icon(Icons.Outlined.Settings, null, Modifier.size(18.dp))
                    Text("Settings", Modifier.padding(start = 8.dp))
                }
            }
            MoreScreen(themeMode, onThemeMode, onOpen = { moreOpen = false; route = it.id }, onSignOut = onSignOut, badges = mapOf("pending" to pending))
        }
    }
}

/** Transactions' quiet light, which every transaction form keeps too, so adding one never changes the stage's colour. */
internal val TransactionsGlow = Glow(GlowFamily.Lime, GlowShape.Quiet)

/**
 * What the bar grows up to show on Add: the page's own things first ([leads]; the first of them loudest), then the three kinds of
 * transaction, the everyday expense leading them when nothing else does.
 */
@Composable
private fun AddPanel(leads: List<PageAdd>, onLead: (PageAdd) -> Unit, onPick: (String) -> Unit) {
    val lead = leads.firstOrNull()
    // scrolls when the bar can give it less height than it needs
    Column(Modifier.verticalScroll(rememberScrollState()).padding(start = 20.dp, end = 20.dp, top = 24.dp, bottom = 8.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text("Add", Modifier.padding(bottom = 4.dp), style = MaterialTheme.typography.headlineSmall)
        leads.forEach { add -> AddChoice(add.label, add.note, Modifier.fillMaxWidth().height(76.dp), loud = add === lead) { onLead(add) } }
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            AddChoice("Expense", if (lead == null) "Most used" else null, Modifier.weight(if (lead == null) 1.4f else 1f), loud = lead == null) { onPick("expense") }
            AddChoice("Income", null, Modifier.weight(1f)) { onPick("income") }
            AddChoice("Transfer", null, Modifier.weight(1f)) { onPick("transfer") }
        }
    }
}

@Composable
private fun AddChoice(title: String, note: String?, modifier: Modifier, loud: Boolean = false, onClick: () -> Unit) {
    androidx.compose.material3.Surface(
        onClick = onClick,
        modifier = modifier.height(96.dp),
        shape = androidx.compose.foundation.shape.RoundedCornerShape(26.dp),
        // the loud one is exact Venom; the rest take the raised fill (Mint Refresh in light, charcoal at night)
        color = if (loud) app.maalu.ui.theme.Lime else MaterialTheme.colorScheme.surfaceContainerHigh,
        contentColor = if (loud) app.maalu.ui.theme.OnLime else MaterialTheme.colorScheme.onSurface,
    ) {
        Column(Modifier.fillMaxSize().padding(horizontal = 14.dp, vertical = 16.dp), verticalArrangement = Arrangement.SpaceBetween) {
            // one line, a little smaller where a narrow phone leaves a third of the row too little for "Transfer"
            Text(
                title, style = MaterialTheme.typography.titleMedium, maxLines = 1, softWrap = false,
                autoSize = androidx.compose.foundation.text.TextAutoSize.StepBased(minFontSize = androidx.compose.ui.unit.TextUnit(12f, androidx.compose.ui.unit.TextUnitType.Sp), maxFontSize = MaterialTheme.typography.titleMedium.fontSize),
            )
            if (note != null) Text(note, Modifier.alpha(0.7f), style = MaterialTheme.typography.labelMedium)
        }
    }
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

