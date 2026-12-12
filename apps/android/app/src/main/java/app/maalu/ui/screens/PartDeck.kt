@file:OptIn(ExperimentalFoundationApi::class)

package app.maalu.ui.screens

import androidx.compose.animation.core.animateDpAsState
import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.background
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.pager.PagerState
import androidx.compose.foundation.pager.VerticalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import androidx.compose.ui.zIndex
import app.maalu.ui.components.Glow
import app.maalu.ui.components.LocalStageGlow
import kotlinx.coroutines.launch
import kotlin.math.abs

/**
 * A deck of full-stage parts that fade into one another on a vertical swipe: Home's, Accounts' and an account's page. [glowOf] is each
 * part's gradient, told to the stage as the part comes on screen. Dots on the left say where you are and take you to a part; with
 * [onHold] (read out as [holdLabel]), a long press on a part, anywhere its own controls are not, or on a dot calls it.
 */
@Composable
internal fun PartDeck(
    pages: Int,
    glowOf: (Int) -> Glow?,
    onHold: (() -> Unit)? = null,
    holdLabel: String? = null,
    // given when a part moves the deck itself, as Accounts' net worth rows do
    deck: PagerState = rememberPagerState { pages },
    // what each page shows, so the deck stays on the same part when a refresh adds or drops one before it
    key: ((Int) -> Any)? = null,
    page: @Composable (Int) -> Unit,
) {
    val scope = rememberCoroutineScope()
    val report = LocalStageGlow.current
    val glow = glowOf(deck.currentPage)
    LaunchedEffect(glow) { report(glow) }
    val haptics = LocalHapticFeedback.current
    val hold by rememberUpdatedState(onHold?.let { { haptics.performHapticFeedback(HapticFeedbackType.LongPress); it() } })

    Box(Modifier.fillMaxSize()) {
        VerticalPager(deck, Modifier.fillMaxSize(), beyondViewportPageCount = 1, key = key) { p ->
            Box(
                // the faded neighbours lie over this part, so the settled one is raised and takes every touch on its whole area (an empty
                // handler does that when there is nothing to hold for)
                Modifier.zIndex(if (p == deck.settledPage) 1f else 0f).fillMaxSize()
                    .pointerInput(Unit) { detectTapGestures(onLongPress = { hold?.invoke() }) }
                    .graphicsLayer {
                        // most of the pager's slide is cancelled, so a part fades and drifts a little instead of sliding off
                        val offset = (deck.currentPage - p) + deck.currentPageOffsetFraction
                        alpha = (1f - abs(offset)).coerceIn(0f, 1f)
                        translationY = offset * size.height * 0.94f
                    },
            ) { page(p) }
        }
        // where you are in the deck; a dot takes you to its part. A long deck shows a window of [MostDots] around the part showing,
        // the dot at an end of the window smaller when there are more parts past it
        if (pages > 1) Column(Modifier.align(Alignment.CenterStart).padding(start = 4.dp), verticalArrangement = Arrangement.spacedBy(2.dp)) {
            val first = if (pages <= MostDots) 0 else (deck.currentPage - MostDots / 2).coerceIn(0, pages - MostDots)
            val last = minOf(pages, first + MostDots) - 1
            for (i in first..last) key(i) {
                val on = i == deck.currentPage
                val more = (i == first && first > 0) || (i == last && last < pages - 1)
                val tall by animateDpAsState(if (on) 22.dp else if (more) 3.dp else 6.dp, MaterialTheme.motionScheme.defaultSpatialSpec(), label = "deck mark")
                Box(
                    Modifier.width(14.dp).height(tall + 6.dp)
                        .combinedClickable(
                            onClickLabel = "Show part ${i + 1}", onLongClickLabel = holdLabel, onLongClick = hold,
                        ) { scope.launch { deck.animateScrollToPage(i) } }
                        .semantics { contentDescription = "Part ${i + 1} of $pages" + if (on) ", showing" else "" },
                    contentAlignment = Alignment.Center,
                ) {
                    Box(Modifier.width(if (more) 3.dp else 5.dp).height(tall).clip(RoundedCornerShape(3.dp)).background(if (on) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = if (more) 0.55f else 1f)))
                }
            }
        }
    }
}

/** The most dots a deck shows at once; a longer deck shows a window of them around the part on screen. */
private const val MostDots = 9
