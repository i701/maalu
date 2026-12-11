package app.maalu.ui.components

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
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.foundation.layout.WindowInsetsSides
import androidx.compose.foundation.layout.asPaddingValues
import androidx.compose.foundation.layout.only
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.max
import androidx.compose.animation.AnimatedVisibility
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
import app.maalu.ui.theme.Lime
import app.maalu.ui.theme.Olive

// An experiment (2026-12-11, the swipeable stage): each everyday section sits on a rounded stage whose soft lights rise from the
// bottom, with the section names on a dial under it and a three-button bar anchored to the bottom edge.

/** The stage's own corners; the page around it stays neutral. */
private val StageShape = RoundedCornerShape(40.dp)

/** What a stage's lights say: the money's mood on Home, a calmer light on the other sections. */
enum class StageMood { Home, Short, Activity, Budget, Quiet }

/** Three soft lights rising from the bottom of a stage (centre, left, right) over its [base]. */
data class StageGlow(val centre: Color, val left: Color, val right: Color, val base: Color)

/**
 * The lights for [mood], all from the accent's one family so the theme holds together: brightest when Home is on track, dimmed to
 * olive when it is short, a spark on Transactions, half strength on Budget, faint elsewhere; paler on a white stage.
 */
fun stageGlow(mood: StageMood, dark: Boolean): StageGlow = if (dark) when (mood) {
    StageMood.Home -> StageGlow(Lime.copy(alpha = 0.78f), Olive, Color(0xCC9DAA12), StageInk)
    StageMood.Short -> StageGlow(Olive.copy(alpha = 0.9f), Color(0xFF3A4200), Lime.copy(alpha = 0.22f), StageInk)
    StageMood.Activity -> StageGlow(Olive.copy(alpha = 0.45f), Color(0xFF1A1C12), Lime.copy(alpha = 0.35f), StageInk)
    StageMood.Budget -> StageGlow(Lime.copy(alpha = 0.5f), Olive.copy(alpha = 0.8f), Color(0x669DAA12), StageInk)
    StageMood.Quiet -> StageGlow(Olive.copy(alpha = 0.35f), Color(0xFF1A1C12), Olive.copy(alpha = 0.25f), StageInk)
} else when (mood) {
    StageMood.Home -> StageGlow(Lime, Color(0xFFF6FFA8), Color(0xFFE2EE5C), Color.White)
    StageMood.Short -> StageGlow(Color(0xFFE6EDB0), Color(0xFFF2F5DA), Lime.copy(alpha = 0.4f), Color.White)
    StageMood.Activity -> StageGlow(Lime.copy(alpha = 0.35f), Color(0xFFF7F9EC), Lime.copy(alpha = 0.55f), Color.White)
    StageMood.Budget -> StageGlow(Lime.copy(alpha = 0.7f), Color(0xFFF1F7C4), Color(0xB3E2EE5C), Color.White)
    StageMood.Quiet -> StageGlow(Lime.copy(alpha = 0.25f), Color(0xFFF7F8F2), Lime.copy(alpha = 0.2f), Color.White)
}

/** The dark stage's own ground, a step off the page's near-black. */
private val StageInk = Color(0xFF0E0F0C)

/** How a screen on the stage tells it Home's money is short, so the lights can dim. A no-op off the stage. */
val LocalStageShort = staticCompositionLocalOf<(Boolean) -> Unit> { {} }

/** The page's own thing for the bar's "+" to offer first, and how to open its form. */
class PageAdd(val label: String, val note: String, val open: () -> Unit)

/** Where the pages on the stage put their [PageAdd]s, by page, for the bar to read the one showing. */
class StageAdds {
    val byPage = mutableStateMapOf<Any, PageAdd>()
}

val LocalStageAdds = staticCompositionLocalOf<StageAdds?> { null }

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
        adds.byPage[page] = mine
        onDispose { if (adds.byPage[page] === mine) adds.byPage.remove(page) }
    }
}

/** True inside a [Stage], so lists there skip their fading edges. */
val LocalOnStage = staticCompositionLocalOf { false }

/**
 * The rounded container a section is shown in: its lights, then a fine grain, under [content]. The lights cross-fade when the mood
 * changes. In light mode a hairline ring and a layered shadow set it apart from the grey page.
 */
@Composable
fun Stage(glow: StageGlow, modifier: Modifier = Modifier, content: @Composable BoxScope.() -> Unit) {
    val spec = MaterialTheme.motionScheme.slowEffectsSpec<Color>()
    val centre by animateColorAsState(glow.centre, spec, label = "stage centre")
    val left by animateColorAsState(glow.left, spec, label = "stage left")
    val right by animateColorAsState(glow.right, spec, label = "stage right")
    val base by animateColorAsState(glow.base, spec, label = "stage base")
    val dark = MaterialTheme.colorScheme.surface.luminance() < 0.5f
    Box(
        modifier
            .then(if (dark) Modifier else Modifier.elevation(3, StageShape))
            .clip(StageShape)
            .drawBehind {
                drawRect(base)
                light(centre, Offset(size.width * 0.5f, size.height * 1.04f), size.width * 1.15f)
                light(left, Offset(size.width * 0.1f, size.height * 0.98f), size.width * 0.75f)
                light(right, Offset(size.width * 0.92f, size.height * 1.02f), size.width * 0.68f)
                // the grain is only a texture: the blurred light should carry the look
                drawRect(Grain, alpha = if (dark) 0.025f else 0.015f)
            },
    ) {
        // a top inset to match the content's 16dp sides, so the first rounded thing on a page sits evenly inside the stage's curve
        Box(Modifier.fillMaxSize().padding(top = 10.dp)) { CompositionLocalProvider(LocalOnStage provides true) { content() } }
    }
}

/** One soft light: full at [centre], easing out the way a deep blur does, gone at [radius]. */
private fun DrawScope.light(color: Color, centre: Offset, radius: Float) = drawRect(
    Brush.radialGradient(
        0f to color,
        0.35f to color.copy(alpha = color.alpha * 0.62f),
        0.7f to color.copy(alpha = color.alpha * 0.18f),
        1f to color.copy(alpha = 0f),
        center = centre,
        radius = radius,
    ),
)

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
                    .selectable(selected = chosen, role = Role.Tab, onClick = { onPick(i) }),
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
fun StageHeader(period: Boolean, home: Boolean, unread: Int, onBell: () -> Unit, modifier: Modifier = Modifier) {
    Row(modifier.fillMaxWidth().padding(horizontal = 16.dp).height(40.dp), verticalAlignment = Alignment.CenterVertically) {
        AnimatedVisibility(period, enter = fadeIn(), exit = fadeOut()) { PeriodPill(home = home) }
        Spacer(Modifier.weight(1f))
        // the badge outside the circle, so the circle does not clip it, and pulled in so the stage's own corner does not either
        BadgedBox(badge = { if (unread > 0) Badge(Modifier.offset(x = (-10).dp, y = 6.dp)) { Text(badgeText(unread)) } }) {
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
 * into Back, since the frame has no top bar.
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
    addPanel: @Composable () -> Unit,
) {
    val dark = MaterialTheme.colorScheme.surface.luminance() < 0.5f
    val motion = MaterialTheme.motionScheme
    val shape = RoundedCornerShape(topStart = 32.dp, topEnd = 32.dp)
    Surface(
        modifier.fillMaxWidth().then(if (dark) Modifier else Modifier.elevation(2, shape)),
        shape = shape,
        color = MaterialTheme.colorScheme.surfaceContainer,
    ) {
        Column(Modifier.fillMaxWidth().windowInsetsPadding(WindowInsets.navigationBars.only(WindowInsetsSides.Horizontal)).padding(bottom = barBottom())) {
            AnimatedVisibility(
                adding,
                enter = expandVertically(motion.defaultSpatialSpec(), expandFrom = Alignment.Bottom) + fadeIn(motion.defaultEffectsSpec()),
                exit = shrinkVertically(motion.fastSpatialSpec(), shrinkTowards = Alignment.Bottom) + fadeOut(motion.fastEffectsSpec()),
            ) { addPanel() }
            Row(
                Modifier.fillMaxWidth().padding(start = 14.dp, top = 10.dp, end = 14.dp).height(56.dp),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                val left = when { adding -> "cancel"; back != null -> "back"; else -> "more" }
                IconButton(onClick = { when { adding -> onCancel(); back != null -> back(); else -> onMore() } }, modifier = Modifier.size(56.dp)) {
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
                IconButton(onClick = onHome, modifier = Modifier.size(width = 88.dp, height = 56.dp)) {
                    Icon(painterResource(R.drawable.maalu_mark), "Home", Modifier.size(40.dp))
                }
                IconButton(onClick = onAdd, enabled = !adding, modifier = Modifier.size(56.dp)) {
                    Icon(Icons.Rounded.Add, "Add", Modifier.size(30.dp))
                }
            }
        }
    }
}
