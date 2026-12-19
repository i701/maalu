package app.maalu.ui.components

import androidx.compose.foundation.background
import androidx.compose.ui.graphics.drawscope.withTransform
import androidx.compose.foundation.border
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.outlined.Notifications
import androidx.compose.material.icons.automirrored.rounded.ArrowBack
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.SideEffect
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.foundation.layout.WindowInsetsSides
import androidx.compose.foundation.layout.asPaddingValues
import androidx.compose.foundation.layout.only
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.max
import androidx.activity.compose.BackHandler
import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.material3.Button
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.ButtonDefaults
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import app.maalu.ui.theme.OnLime
import androidx.compose.animation.Crossfade
import androidx.compose.animation.expandVertically
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.shrinkVertically
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.material.icons.rounded.Close
import androidx.compose.material.icons.rounded.MoreHoriz
import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.animateDpAsState
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxScope
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBars
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Add
import androidx.compose.material3.Badge
import androidx.compose.material3.BadgedBox
import androidx.compose.material3.ExperimentalMaterial3ExpressiveApi
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.getValue
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.BlendMode
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.CompositingStrategy
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.graphics.luminance
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.dp
import app.maalu.R
import app.maalu.data.badgeText
import app.maalu.ui.theme.LightColors
import app.maalu.ui.theme.Lime
import app.maalu.ui.theme.MintRefresh
import app.maalu.ui.theme.Olive
import app.maalu.ui.theme.Tuatara
import app.maalu.ui.theme.Venom

// An experiment (2026-12-11, the swipeable stage): each everyday section sits on a rounded stage whose soft lights rise from the
// bottom, with the section names on a dial under it and a three-button bar anchored to the bottom edge.

/** The stage's own corners; the page around it stays neutral. */
private val StageShape = RoundedCornerShape(40.dp)

/** The stage's top inset, matching the content's 16dp sides, so the first rounded thing (the header) sits evenly inside its curve. */
val StageInset = 10.dp

/** The room a page leaves at its top for the stage's header floating over it: the inset, the header's 40dp row and a 6dp gap. */
val StageTop = StageInset + 40.dp + 6.dp

/** [StageTop] for the sections, which scroll up under the header; 0 where nothing floats over the content. */
val LocalStageTop = staticCompositionLocalOf { 0.dp }

/**
 * What scrolls up under the floating header fades out before it reaches the pills, so the stage's own colour and glow show through
 * (a scroll edge, as iOS draws one): clear just under the header row, easing in softly over the next 68dp. It comes in once the page
 * has [scrolled] (and eases away at the top), so a page at rest is untouched.
 */
@Composable
fun Modifier.underStageHeader(scrolled: Boolean): Modifier {
    val shown by animateFloatAsState(if (scrolled) 1f else 0f, MaterialTheme.motionScheme.defaultEffectsSpec(), label = "scroll edge")
    return graphicsLayer { compositingStrategy = CompositingStrategy.Offscreen }.drawWithContent {
        drawContent()
        if (shown <= 0f) return@drawWithContent
        val clear = (StageInset + 34.dp).toPx()
        val solid = (StageTop + 56.dp).toPx()
        val gone = 1f - shown
        // eased: slow to come in near the header, then quicker, so the edge has no line
        drawRect(
            Brush.verticalGradient(
                0f to Color.Black.copy(alpha = gone), clear / solid to Color.Black.copy(alpha = gone),
                (clear + (solid - clear) * 0.45f) / solid to Color.Black.copy(alpha = gone + shown * 0.3f),
                1f to Color.Black, endY = solid,
            ),
            blendMode = BlendMode.DstIn,
        )
    }
}

/** A gradient family from the palette: one hue and its shades, pale to night (the "00 · Design system" board). */
enum class GlowFamily(val pale: Color, val main: Color, val deep: Color, val dim: Color, val night: Color) {
    Lime(MintRefresh, Venom, Color(0xFF9CB11B), Olive, Color(0xFF1A1C13)),
    Amber(Color(0xFFFFE6B0), Color(0xFFFFC65C), Color(0xFFF0A23B), Color(0xFF8A5600), Color(0xFF2A1A04)),
    Coral(Color(0xFFFFD9CC), Color(0xFFFF7A66), Color(0xFFE0533E), Color(0xFFB4402F), Color(0xFF2A0D08)),
}

/** How a gradient fills the stage: rising from the bottom, filling most of it (the top third stays clear), or a low quiet light. */
enum class GlowShape { Rising, Full, Quiet }

/** A stage gradient: one family and its shades, never two families together, in one shape. */
data class Glow(val family: GlowFamily, val shape: GlowShape)

/** The dark stage's own ground, a clear step up from the black page so the two read apart. */
private val StageInk = Color(0xFF1C1B19)

/** How Home tells the stage which gradient the part on screen wants (null: the section's own). A no-op off the stage. */
val LocalStageGlow = staticCompositionLocalOf<(Glow?) -> Unit> { {} }

/** The page's own thing for the bar's "+" to offer first, and how to open its form. */
class PageAdd(val label: String, val note: String, val open: () -> Unit)

/** Where the pages on the stage put their [PageAdd]s, by page, for the bar to read the one showing. */
class StageAdds {
    // a page may offer more than one thing (Budget: a limit and a goal), in the order it asked for them
    val byPage = mutableStateMapOf<Any, List<PageAdd>>()
}

val LocalStageAdds = staticCompositionLocalOf<StageAdds?> { null }

/** Where the pages on the stage put a control of their own for the header's left side, by page, for the header to read the one showing. */
class StageLeads {
    val byPage = mutableStateMapOf<Any, @Composable () -> Unit>()
}

val LocalStageLeads = staticCompositionLocalOf<StageLeads?> { null }

/** Puts [content] in the stage's header, left of the bell, while this page is showing (Transactions' search); gone when it leaves. */
@Composable
fun StageLead(content: @Composable () -> Unit) {
    val leads = LocalStageLeads.current ?: return
    val page = LocalStagePage.current ?: return
    val latest by rememberUpdatedState(content)
    DisposableEffect(leads, page) {
        val mine: @Composable () -> Unit = { latest() }
        leads.byPage[page] = mine
        onDispose { if (leads.byPage[page] === mine) leads.byPage.remove(page) }
    }
}

/** The page a piece of the stage belongs to (a section or a page from More), so its [StageAdd] is filed under it. */
val LocalStagePage = staticCompositionLocalOf<Any?> { null }

/**
 * Offers [label] as the first thing the bar's "+" adds while this page is on the stage, opening the page's own form with [open].
 * Takes the place of a page's floating Add button. Does nothing off the stage.
 */
@Composable
fun StageAdd(label: String, open: () -> Unit) {
    val adds = LocalStageAdds.current ?: return
    val page = LocalStagePage.current ?: return
    val latest by rememberUpdatedState(open)
    DisposableEffect(adds, page, label) {
        val mine = PageAdd(label, "On this page") { latest() }
        adds.byPage[page] = adds.byPage[page].orEmpty() + mine
        onDispose { adds.byPage[page]?.let { list -> (list - mine).let { if (it.isEmpty()) adds.byPage.remove(page) else adds.byPage[page] = it } } }
    }
}

/**
 * A task a page is in the middle of, holding the bar: its [title] on the dial, Cancel on the left, [done] on the right, and [more]
 * (a second way to finish, such as saving and adding another) just left of it.
 */
class BarTask(title: String, done: String, val onDone: () -> Unit, val onCancel: () -> Unit, more: BarAction? = null) {
    // kept current in place, so a task whose words change keeps its place in the stack
    var title by mutableStateOf(title)
    var done by mutableStateOf(done)
    var more by mutableStateOf(more)
}

/** A second action on a task's bar: its [label], what a screen reader says for it ([spoken]), and what it does. */
class BarAction(val label: String, val spoken: String, val onClick: () -> Unit)

/** Where a page on the stage puts the [BarTask] it is in the middle of, for the bar to show. */
class StageTasks {
    // a stack, so a task opened from inside another (a form from a form) gives the bar back to it when it ends
    internal val stack = mutableStateListOf<BarTask>()
    val current: BarTask? get() = stack.lastOrNull()
}

val LocalStageTasks = staticCompositionLocalOf<StageTasks?> { null }

/**
 * While this is composed and [active], the bar belongs to a task on the stage (arranging, say): the page keeps the work and the bar
 * keeps the way out, Cancel ([onCancel], also on back) on the left and [done] ([onDone]) on the right. Does nothing off the stage.
 * A task that has been closed but is still fading out passes `active = false`, so it lets go of the bar at once and its Done can no
 * longer save what was cancelled.
 */
@Composable
fun StageTask(title: String, done: String = "Done", onDone: () -> Unit, onCancel: () -> Unit, active: Boolean = true, more: BarAction? = null) {
    val tasks = LocalStageTasks.current ?: return
    val finish by rememberUpdatedState(onDone)
    val cancel by rememberUpdatedState(onCancel)
    val live by rememberUpdatedState(active)
    val moreClick by rememberUpdatedState(more?.onClick)
    // one entry for the task's whole life, its words kept current in place: putting a new one in on every change would move it
    // above a task opened from it, and the bar would show the wrong one. The taps are checked again, for one that lands between
    // closing and the bar catching up
    val mine = remember(tasks) { BarTask(title, done, { if (live) finish() }, { if (live) cancel() }) }
    val moreAction = remember(more?.label, more?.spoken) { more?.let { m -> BarAction(m.label, m.spoken) { if (live) moreClick?.invoke() } } }
    SideEffect { mine.title = title; mine.done = done; mine.more = moreAction }
    DisposableEffect(tasks, active) {
        if (!active) return@DisposableEffect onDispose {}
        tasks.stack += mine
        onDispose { tasks.stack.remove(mine) }
    }
    BackHandler(enabled = active) { cancel() }
}

/** A form a page has put on the stage in place of a window of its own, with the gradient it asks for (null: the quiet lime every form shares). */
class StageSheet(content: @Composable () -> Unit, glow: Glow?) {
    var content by mutableStateOf(content)
    var glow by mutableStateOf(glow)
}

/** The forms on the stage, newest last: the shell draws the newest over the page. */
class StageSheets {
    internal val stack = mutableStateListOf<StageSheet>()
    val current: StageSheet? get() = stack.lastOrNull()
}

val LocalStageSheets = staticCompositionLocalOf<StageSheets?> { null }

/**
 * Hands [content] to the shell to draw on the stage over the page while this is composed, and says whether it could: off the stage
 * (sign-in, say) it returns false and the caller opens its own window. The caller stays composed underneath and keeps the state;
 * it should hold the bar itself with [StageTask], so the bar lets go the moment it closes, not when the stage has faded it out.
 */
@Composable
fun stageSheet(glow: Glow? = null, content: @Composable () -> Unit): Boolean {
    val sheets = LocalStageSheets.current ?: return false
    val sheet = remember { StageSheet(content, glow) }
    SideEffect { sheet.content = content; sheet.glow = glow }
    DisposableEffect(sheets) {
        sheets.stack += sheet
        onDispose { sheets.stack.remove(sheet) }
    }
    return true
}

/** True inside a [Stage], so lists there skip their fading edges. */
val LocalOnStage = staticCompositionLocalOf { false }

/**
 * The rounded container a section is shown in: its gradient, then a fine grain, under [content]. A new gradient cross-fades in.
 * In light mode a hairline ring and a layered shadow set it apart from the grey page.
 */
@Composable
fun Stage(glow: Glow, modifier: Modifier = Modifier, content: @Composable BoxScope.() -> Unit) {
    val dark = MaterialTheme.colorScheme.surface.luminance() < 0.5f
    Box(
        modifier
            // set apart from the page: a hairline in dark mode, a ring and a layered shadow in light
            .then(if (dark) Modifier.border(1.dp, Color.White.copy(alpha = 0.06f), StageShape) else Modifier.elevation(3, StageShape))
            .clip(StageShape)
            .background(if (dark) StageInk else LightColors.surfaceContainerLow),
    ) {
        Crossfade(glow, Modifier.matchParentSize(), animationSpec = MaterialTheme.motionScheme.slowEffectsSpec(), label = "stage glow") { g ->
            Box(Modifier.fillMaxSize().drawBehind { drawGlow(g, dark) })
        }
        // the grain is only a texture: the gradient should carry the look
        Box(Modifier.matchParentSize().drawBehind { drawRect(Grain, alpha = if (dark) 0.025f else 0.015f) })
        // the content runs to the stage's edge, so what scrolls is cut by the stage itself; the header and the pages keep [StageInset]
        // and [StageTop] from it
        Box(Modifier.fillMaxSize()) { CompositionLocalProvider(LocalOnStage provides true) { content() } }
    }
}

/**
 * The design system's recipes, drawn from the back: in dark the gradient climbs from night through the family's deep and main shades to
 * its pale core, like light rising under the content; in light it runs the other way, from the deep shade at the bottom through main and
 * pale to white, so it keeps a dark-to-light range on a white stage. Every shade fades out into a clear copy of itself, never into clear
 * black, which would darken it on the way and draw a rim; and the light spreads wider than the stage, so it reads as a wash, not a dome.
 */
// the wide light under each recipe reaches about twice the stage's width: on a tall stage anything narrower is near round in pixels
// and reads as a dome, where this keeps the fade's height and spreads it evenly across
private fun DrawScope.drawGlow(g: Glow, dark: Boolean) {
    val f = g.family
    when (g.shape) {
        GlowShape.Rising -> if (dark) {
            drawRect(Brush.verticalGradient(0.35f to f.night.copy(alpha = 0f), 1f to f.night))
            ellipse(0.12f, 1.04f, 0.40f, 0.34f, 0f to f.main.copy(alpha = 0.5f), 0.5f to f.main.copy(alpha = 0.16f), 1f to f.main.copy(alpha = 0f))
            ellipse(0.88f, 1.04f, 0.40f, 0.34f, 0f to f.main.copy(alpha = 0.5f), 0.5f to f.main.copy(alpha = 0.16f), 1f to f.main.copy(alpha = 0f))
            ellipse(
                0.5f, 1.14f, 2.0f, 0.58f,
                0f to f.pale, 0.14f to f.main, 0.32f to f.deep, 0.5f to f.dim.copy(alpha = 0.8f), 0.7f to f.dim.copy(alpha = 0.32f), 1f to f.dim.copy(alpha = 0f),
            )
        } else {
            drawRect(Brush.verticalGradient(0.42f to f.pale.copy(alpha = 0f), 1f to f.pale))
            ellipse(0.12f, 1.06f, 0.42f, 0.36f, 0f to f.main.copy(alpha = 0.7f), 0.55f to f.main.copy(alpha = 0.22f), 1f to f.main.copy(alpha = 0f))
            ellipse(0.88f, 1.06f, 0.42f, 0.36f, 0f to f.main.copy(alpha = 0.7f), 0.55f to f.main.copy(alpha = 0.22f), 1f to f.main.copy(alpha = 0f))
            ellipse(
                0.5f, 1.16f, 2.1f, 0.62f,
                0f to f.deep, 0.18f to f.main, 0.42f to f.pale, 0.7f to f.pale.copy(alpha = 0.4f), 1f to f.pale.copy(alpha = 0f),
            )
        }
        GlowShape.Full -> if (dark) {
            drawRect(f.night)
            ellipse(0.5f, 1.12f, 2.0f, 0.6f, 0f to f.pale, 0.26f to f.main, 0.6f to f.main.copy(alpha = 0.35f), 1f to f.main.copy(alpha = 0f))
            ellipse(0.76f, 0.80f, 0.55f, 0.38f, 0f to f.main.copy(alpha = 0.75f), 0.5f to f.main.copy(alpha = 0.22f), 1f to f.main.copy(alpha = 0f))
            ellipse(0.30f, 0.74f, 0.6f, 0.42f, 0f to f.deep, 0.55f to f.deep.copy(alpha = 0.28f), 1f to f.deep.copy(alpha = 0f))
            drawRect(Brush.verticalGradient(0f to StageInk, 0.26f to StageInk, 0.6f to StageInk.copy(alpha = 0f)))
        } else {
            drawRect(Brush.verticalGradient(0.32f to f.pale.copy(alpha = 0f), 1f to f.pale))
            ellipse(0.5f, 1.14f, 2.1f, 0.62f, 0f to f.deep, 0.22f to f.main, 0.5f to f.pale, 1f to f.pale.copy(alpha = 0f))
            ellipse(0.76f, 0.82f, 0.52f, 0.36f, 0f to f.main.copy(alpha = 0.7f), 0.55f to f.main.copy(alpha = 0.2f), 1f to f.main.copy(alpha = 0f))
            ellipse(0.30f, 0.78f, 0.58f, 0.4f, 0f to f.main.copy(alpha = 0.7f), 0.55f to f.main.copy(alpha = 0.2f), 1f to f.main.copy(alpha = 0f))
        }
        GlowShape.Quiet -> if (dark) {
            drawRect(Brush.verticalGradient(0.5f to f.night.copy(alpha = 0f), 1f to f.night))
            ellipse(0.5f, 1.16f, 1.9f, 0.44f, *quietLight(f, dark))
        } else {
            ellipse(0.5f, 1.16f, 1.9f, 0.46f, *quietLight(f, dark))
        }
    }
}

/** The quiet recipe's light (Transactions' own), shared with the top of a sheet so the two match. */
internal fun quietLight(f: GlowFamily, dark: Boolean): Array<Pair<Float, Color>> =
    if (dark) arrayOf(0f to f.deep.copy(alpha = 0.75f), 0.45f to f.dim.copy(alpha = 0.4f), 1f to f.dim.copy(alpha = 0f))
    else arrayOf(0f to f.main.copy(alpha = 0.7f), 0.45f to f.pale.copy(alpha = 0.55f), 1f to f.pale.copy(alpha = 0f))

/**
 * A radial gradient stretched into an ellipse, centred at ([cx], [cy]) and reaching [rx] of the width and [ry] of the height, as CSS
 * draws `radial-gradient(rx ry at cx cy, …)`: a circle of radius rx squashed to ry about its centre.
 */
private fun DrawScope.ellipse(cx: Float, cy: Float, rx: Float, ry: Float, vararg stops: Pair<Float, Color>) {
    val centre = Offset(size.width * cx, size.height * cy)
    val radius = size.width * rx
    withTransform({ scale(1f, size.height * ry / radius, pivot = centre) }) {
        drawCircle(Brush.radialGradient(*stops, center = centre, radius = radius), radius = radius, center = centre)
    }
}

/**
 * The section names as a dial: the one at [at] sits in the middle, larger and in full ink, the others slide aside and fade out at the
 * edges, the chosen one in the accent. [lit] is false while a page from Settings covers the sections, so none reads as chosen. Each name is a tab.
 */
@OptIn(ExperimentalMaterial3ExpressiveApi::class)
@Composable
fun SectionDial(labels: List<String>, at: Int, lit: Boolean, onPick: (Int) -> Unit, modifier: Modifier = Modifier) {
    val slot = 120.dp
    val motion = MaterialTheme.motionScheme
    // the chosen name takes the accent: lime in dark mode, olive in light, where lime text would not read
    val ink = MaterialTheme.colorScheme.primary
    val quiet = MaterialTheme.colorScheme.onSurfaceVariant
    BoxWithConstraints(
        modifier
            .fillMaxWidth()
            .height(48.dp)
            // offscreen, so the fade cuts into the names only
            .graphicsLayer { compositingStrategy = CompositingStrategy.Offscreen }
            .drawWithContent {
                drawContent()
                drawRect(Brush.horizontalGradient(0f to Color.Transparent, 0.2f to Color.Black, 0.8f to Color.Black, 1f to Color.Transparent), blendMode = BlendMode.DstIn)
            }
            .selectableGroup(),
    ) {
        val shift by animateDpAsState(maxWidth / 2 - slot * at - slot / 2, motion.defaultSpatialSpec(), label = "dial")
        labels.forEachIndexed { i, label ->
            val chosen = lit && i == at
            val scale by animateFloatAsState(if (chosen) 1.3f else 1f, motion.defaultSpatialSpec(), label = "dial name")
            val color by animateColorAsState(if (chosen) ink else quiet, motion.defaultEffectsSpec(), label = "dial ink")
            Box(
                Modifier
                    .offset { IntOffset((shift + slot * i).roundToPx(), 0) }
                    .width(slot)
                    .fillMaxHeight()
                    // no highlight: the chosen name already grows and takes the accent, and the press and hover layer lingered as a grey
                    // block behind a name (under a mouse, and on phones after a tap while the dial slid); still a tab to screen readers
                    .selectable(selected = chosen, interactionSource = null, indication = null, role = Role.Tab, onClick = { onPick(i) }),
                contentAlignment = Alignment.Center,
            ) {
                Text(
                    label,
                    Modifier.graphicsLayer { scaleX = scale; scaleY = scale },
                    color = color,
                    style = MaterialTheme.typography.bodyLarge,
                    fontWeight = if (chosen) FontWeight.Medium else FontWeight.Normal,
                    maxLines = 1,
                    softWrap = false,
                )
            }
        }
    }
}

/**
 * The stage's own header, the same on every page: the period pill on the left where the page follows the budget period ([period];
 * [home] lets it pick a custom range), and the bell always at the top right with its unread count. A row of its own, so it never
 * covers a page's search field.
 */
@Composable
fun StageHeader(
    period: Boolean, home: Boolean, unread: Int, onBell: () -> Unit, modifier: Modifier = Modifier, bell: Boolean = true,
    // a page's own control in the period's place, filling the row up to the bell (Transactions' search)
    lead: (@Composable () -> Unit)? = null,
) {
    Row(modifier.fillMaxWidth().padding(horizontal = 16.dp).height(40.dp), verticalAlignment = Alignment.CenterVertically) {
        if (lead != null) Box(Modifier.weight(1f).padding(end = 10.dp)) { lead() }
        else {
            AnimatedVisibility(period, enter = fadeIn(), exit = fadeOut()) { PeriodPill(home = home) }
            Spacer(Modifier.weight(1f))
        }
        // the badge outside the circle, so the circle does not clip it, and pulled in so the stage's own corner does not either
        // hidden while a task holds the bar, so nothing leads away from it but Cancel and Done
        AnimatedVisibility(bell, enter = fadeIn(), exit = fadeOut()) { BadgedBox(badge = { if (unread > 0) Badge(Modifier.offset(x = (-10).dp, y = 6.dp)) { Text(badgeText(unread)) } }) {
            Surface(
                onClick = onBell,
                modifier = Modifier.size(40.dp),
                shape = CircleShape,
                color = MaterialTheme.colorScheme.surfaceContainerHigh,
                border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
            ) {
                Box(contentAlignment = Alignment.Center) {
                    Icon(Icons.Outlined.Notifications, if (unread > 0) "Notifications, $unread unread" else "Notifications", Modifier.size(20.dp))
                }
            }
        }
        }
    }
}

/** A page that is not one of the dial's sections (a page from More, an account's own page), named where the dial sits, in the accent. */
@Composable
fun PageName(name: String, modifier: Modifier = Modifier) {
    Box(modifier.fillMaxWidth().height(48.dp).semantics { heading() }, contentAlignment = Alignment.Center) {
        Text(
            name,
            Modifier.padding(horizontal = 24.dp),
            color = MaterialTheme.colorScheme.primary,
            style = MaterialTheme.typography.titleLarge,
            fontWeight = FontWeight.Medium,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
        )
    }
}

/** [StageBar]'s row: 10dp of air above its 56dp buttons. */
private val StageBarRow = 66.dp

/**
 * The air under [StageBar]'s buttons, as in the mock: 34dp on a phone with the gesture bar (its 24dp inset and 10dp more), the same
 * where there is no gesture bar at all, and more under three-button navigation, which needs it.
 */
@Composable
private fun barBottom(): Dp = max(WindowInsets.navigationBars.asPaddingValues().calculateBottomPadding(), 24.dp) + 10.dp

/** The room [StageBar] takes while folded, for the frame's bottom slot: the bar itself floats above the frame, so it can grow up over it. */
@Composable
fun StageBarSpace() {
    Spacer(Modifier.fillMaxWidth().height(StageBarRow + barBottom()))
}

/**
 * The bar anchored to the bottom edge, round only at its top corners and running on under the system's gesture area: More on the
 * left (with the count of things waiting), the Maalu mark for Home in the middle, Add on the right. While [adding] the bar grows
 * upward to show [addPanel], Add greys out and More turns into Cancel. On a page with somewhere to go back to ([back]), More turns
 * into Back, since the frame has no top bar. While a [task] holds it, the bar is the task's: Cancel on the left, its Done on the right.
 */
@OptIn(ExperimentalMaterial3ExpressiveApi::class)
@Composable
fun StageBar(
    adding: Boolean,
    onMore: () -> Unit,
    onHome: () -> Unit,
    onAdd: () -> Unit,
    onCancel: () -> Unit,
    waiting: Int,
    modifier: Modifier = Modifier,
    back: (() -> Unit)? = null,
    task: BarTask? = null,
    addPanel: @Composable () -> Unit,
) {
    val dark = MaterialTheme.colorScheme.surface.luminance() < 0.5f
    val motion = MaterialTheme.motionScheme
    val shape = RoundedCornerShape(topStart = 32.dp, topEnd = 32.dp)
    Surface(
        // a task's Done rides above the keyboard, so a form on the stage can be saved while typing
        modifier.fillMaxWidth().then(if (task != null) Modifier.imePadding() else Modifier).then(if (dark) Modifier else Modifier.elevation(2, shape)),
        shape = shape,
        // the bar is white in light (over the Starked page) and Tuatara at night; the mint tiles in the add panel step off it
        color = if (dark) Tuatara else Color.White,
    ) {
        Column(Modifier.fillMaxWidth().windowInsetsPadding(WindowInsets.navigationBars.only(WindowInsetsSides.Horizontal)).padding(bottom = barBottom())) {
            // weighted, so in a short window the panel takes only what the button row leaves, and the row stays on screen
            AnimatedVisibility(
                adding,
                modifier = Modifier.weight(1f, fill = false),
                enter = expandVertically(motion.defaultSpatialSpec(), expandFrom = Alignment.Bottom) + fadeIn(motion.defaultEffectsSpec()),
                exit = shrinkVertically(motion.fastSpatialSpec(), shrinkTowards = Alignment.Bottom) + fadeOut(motion.fastEffectsSpec()),
            ) { addPanel() }
            Row(
                Modifier.fillMaxWidth().padding(start = 14.dp, top = 10.dp, end = 14.dp).height(56.dp),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                val left = when { task != null || adding -> "cancel"; back != null -> "back"; else -> "more" }
                IconButton(onClick = { when { task != null -> task.onCancel(); adding -> onCancel(); back != null -> back(); else -> onMore() } }, modifier = Modifier.size(56.dp)) {
                    Crossfade(left, animationSpec = motion.fastEffectsSpec(), label = "left button") { which ->
                        when (which) {
                            "cancel" -> Icon(Icons.Rounded.Close, "Cancel", Modifier.size(28.dp))
                            "back" -> Icon(Icons.AutoMirrored.Rounded.ArrowBack, "Back", Modifier.size(28.dp))
                            else -> BadgedBox(badge = { if (waiting > 0) Badge { Text(badgeText(waiting)) } }) {
                                Icon(Icons.Rounded.MoreHoriz, if (waiting > 0) "More, $waiting waiting" else "More", Modifier.size(30.dp))
                            }
                        }
                    }
                }
                // a task hides Home, so the way out of it is Cancel or Done
                AnimatedVisibility(task == null, enter = fadeIn(motion.fastEffectsSpec()), exit = fadeOut(motion.fastEffectsSpec())) {
                    // off as soon as a task takes the bar, not when the fade ends, so it cannot change the page under the task
                    IconButton(onClick = onHome, enabled = task == null, modifier = Modifier.size(width = 88.dp, height = 56.dp)) {
                        Icon(painterResource(R.drawable.maalu_mark), "Home", Modifier.size(40.dp))
                    }
                }
                AnimatedContent(task?.let { it.done to it.more?.label }, transitionSpec = { fadeIn(motion.fastEffectsSpec()) togetherWith fadeOut(motion.fastEffectsSpec()) }, label = "right buttons") { labels ->
                    if (labels == null) IconButton(onClick = onAdd, enabled = !adding, modifier = Modifier.size(56.dp)) {
                        Icon(Icons.Rounded.Add, "Add", Modifier.size(30.dp))
                    }
                    else Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                        // the second way to finish sits beside Done, quieter than it; weighted, so Done is measured first and keeps its room,
                        // and in a narrow window with large text this one gives way and ends in "…" (its full name is still read out)
                        val more = task?.more
                        if (labels.second != null && more != null) OutlinedButton(
                            onClick = { more.onClick() },
                            shapes = ButtonDefaults.shapes(),
                            border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
                            contentPadding = PaddingValues(horizontal = 18.dp),
                            modifier = Modifier.weight(1f, fill = false).height(52.dp).semantics { contentDescription = more.spoken },
                        ) { Text(labels.second.orEmpty(), style = MaterialTheme.typography.titleSmall, maxLines = 1, overflow = TextOverflow.Ellipsis) }
                        Button(
                            onClick = { task?.onDone?.invoke() },
                            shapes = ButtonDefaults.shapes(),
                            colors = ButtonDefaults.buttonColors(containerColor = Lime, contentColor = OnLime),
                            contentPadding = PaddingValues(horizontal = 32.dp),
                            modifier = Modifier.height(52.dp),
                        ) { Text(labels.first, style = MaterialTheme.typography.titleMedium) }
                    }
                }
            }
        }
    }
}
