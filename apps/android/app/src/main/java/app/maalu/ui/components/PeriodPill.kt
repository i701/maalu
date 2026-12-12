package app.maalu.ui.components

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.KeyboardArrowLeft
import androidx.compose.material.icons.automirrored.rounded.KeyboardArrowRight
import androidx.compose.material.icons.rounded.Close
import androidx.compose.material.icons.rounded.Refresh
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.compositionLocalOf
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp

/** The budget period the pages on the stage show, and how to move it: what [PeriodPill] reads. The frame owns it. */
class PeriodControls(
    /** The period's dates ("25 Nov – 24 Dec"), or "…" until they are known. */
    val label: String,
    /** The Dashboard's own dates, when a custom range is chosen there. */
    val rangeLabel: String?,
    /** The period is known, so the arrows can step from it. */
    val ready: Boolean,
    val failed: Boolean,
    val previous: () -> Unit,
    val next: () -> Unit,
    val retry: () -> Unit,
    val pickRange: () -> Unit,
    val clearRange: () -> Unit,
)

val LocalPeriod = compositionLocalOf<PeriodControls?> { null }

private val PillShape = RoundedCornerShape(20.dp)

/**
 * The slim period pill at the top of a page that follows the budget period (Home, Budget, Categories): ‹ dates ›, in place of the old
 * top bar's arrows. On Home ([home]) the dates also open a custom range, and a chosen range shows with a way back to periods.
 */
@Composable
fun PeriodPill(modifier: Modifier = Modifier, home: Boolean = false) {
    val p = LocalPeriod.current ?: return
    val range = p.rangeLabel?.takeIf { home }
    Surface(
        modifier.height(40.dp),
        shape = PillShape,
        color = MaterialTheme.colorScheme.surfaceContainerHigh,
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            when {
                range != null -> {
                    Dates(range, Modifier.padding(start = 16.dp), onClickLabel = "Choose other dates", onClick = p.pickRange)
                    IconButton(onClick = p.clearRange, modifier = Modifier.size(40.dp)) { Icon(Icons.Rounded.Close, "Back to periods", Modifier.size(18.dp)) }
                }
                p.failed -> {
                    Dates("Period unavailable", Modifier.padding(start = 16.dp))
                    IconButton(onClick = p.retry, modifier = Modifier.size(40.dp)) { Icon(Icons.Rounded.Refresh, "Try loading the period again", Modifier.size(18.dp)) }
                }
                else -> {
                    IconButton(onClick = p.previous, enabled = p.ready, modifier = Modifier.size(40.dp)) {
                        Icon(Icons.AutoMirrored.Rounded.KeyboardArrowLeft, "Previous period", Modifier.size(20.dp))
                    }
                    Dates(p.label, onClickLabel = "Choose dates", onClick = if (home) p.pickRange else null)
                    IconButton(onClick = p.next, enabled = p.ready, modifier = Modifier.size(40.dp)) {
                        Icon(Icons.AutoMirrored.Rounded.KeyboardArrowRight, "Next period", Modifier.size(20.dp))
                    }
                }
            }
        }
    }
}

@Composable
private fun Dates(text: String, modifier: Modifier = Modifier, onClickLabel: String? = null, onClick: (() -> Unit)? = null) {
    Text(
        text,
        (if (onClick != null) modifier.clickable(onClickLabel = onClickLabel, onClick = onClick) else modifier).padding(horizontal = 4.dp, vertical = 8.dp),
        style = MaterialTheme.typography.labelLarge,
        fontWeight = FontWeight.Medium,
        maxLines = 1,
    )
}
