package app.maalu.ui.components

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.LocalContentColor
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.lerp
import androidx.compose.ui.graphics.luminance
import androidx.compose.ui.unit.dp

// The summaries drawn flat on the page, as on iOS: no card, only text and drawing in the summary's own hue.

/** The summaries' hue: the accent's hue deepened, which [summaryInk] lightens in dark mode and deepens to a readable olive in light. */
val SummaryHue = Color(0xFFA6B22A)

/** [hue] deepened for light mode and lightened for dark, so text in it reads on the page. */
@Composable
fun summaryInk(hue: Color): Color =
    if (MaterialTheme.colorScheme.surface.luminance() < 0.5f) lerp(hue, Color.White, 0.55f) else lerp(hue, Color.Black, 0.4f)

@Composable
fun FlatSummary(hue: Color, content: @Composable ColumnScope.() -> Unit) {
    CompositionLocalProvider(LocalContentColor provides summaryInk(hue)) {
        Column(Modifier.fillMaxWidth().padding(horizontal = 6.dp, vertical = 8.dp), verticalArrangement = Arrangement.spacedBy(6.dp), content = content)
    }
}

/** A small tinted pill in the summary's ink: a link, or a fact like "until 4 Dec". */
@Composable
fun SummaryPill(text: String, modifier: Modifier = Modifier, onClick: (() -> Unit)? = null) {
    val ink = LocalContentColor.current
    val label: @Composable () -> Unit = { Text(text, Modifier.padding(horizontal = 12.dp, vertical = 6.dp), style = MaterialTheme.typography.labelLarge) }
    if (onClick == null) Surface(modifier, shape = CircleShape, color = ink.copy(alpha = 0.1f), contentColor = ink, content = label)
    else Surface(onClick = onClick, modifier = modifier, shape = CircleShape, color = ink.copy(alpha = 0.1f), contentColor = ink, content = label)
}
