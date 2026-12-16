package app.maalu.ui.theme

import androidx.compose.ui.graphics.luminance
import androidx.compose.runtime.Composable
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ColorScheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.ui.graphics.Color

// The mobile redesign's palette (the Paper file "Maalu Designs", 00 · Design system): the page stays neutral, near-black or soft
// grey, and the green-charcoal tones are for what sits on it (cards, tiles, sheets, raised fills). Lime is the one accent. This
// parts from the web's blue on purpose; the iOS app is to follow.
// Light mode can't use lime as primary, since lime text on white is unreadable: there primary is the deep olive and lime is the
// container (chosen chips, the bright tile).

/** The accent, exactly the reference's yellow-green (chosen 2026-12-11): the dark primary and the light primary container. */
val Lime = Color(0xFFEDFE56)
/** Lime's hue deepened until white text on it passes 4.5:1 (6.5:1): the light primary. */
val Olive = Color(0xFF5A6400)
/** Ink on lime. */
val OnLime = Color(0xFF151A08)
/**
 * Lime's in-between step, halfway from [Lime] to the ramp's deep #9DAA12 (added 2026-12-14): a lime that still reads as lime but
 * stands off the lime light of the light stage, where pure lime vanished and the deep shade went muddy. Under [OnLime] ink (10:1).
 */
val LimeMid = Color(0xFFC5D434)

val LightColors: ColorScheme = lightColorScheme(
    primary = Olive,
    onPrimary = Color(0xFFFFFFFF),
    primaryContainer = Lime,
    onPrimaryContainer = OnLime,
    inversePrimary = Lime,
    secondary = Color(0xFF5A6150),
    onSecondary = Color(0xFFFFFFFF),
    secondaryContainer = Color(0xFFE2EAD0),
    onSecondaryContainer = Color(0xFF1F2A0A),
    tertiary = Color(0xFF8A5600),
    onTertiary = Color(0xFFFFFFFF),
    tertiaryContainer = Color(0xFFFFDDB0),
    onTertiaryContainer = Color(0xFF2C1700),
    // the palette's coral, deepened until it reads on white (5.7:1), and its pale tint
    error = Color(0xFFB4402F),
    onError = Color(0xFFFFFFFF),
    errorContainer = Color(0xFFFFD9CC),
    onErrorContainer = Color(0xFF5C1A10),
    background = Color(0xFFECEDEF),
    onBackground = OnLime,
    surface = Color(0xFFECEDEF),
    onSurface = OnLime,
    surfaceVariant = Color(0xFFE3E7DA),
    onSurfaceVariant = Color(0xFF555C4B),
    surfaceDim = Color(0xFFDDDED9),
    surfaceBright = Color(0xFFFFFFFF),
    surfaceContainerLowest = Color(0xFFFFFFFF),
    surfaceContainerLow = Color(0xFFFFFFFF),
    surfaceContainer = Color(0xFFFFFFFF),
    surfaceContainerHigh = Color(0xFFEEF2E4),
    surfaceContainerHighest = Color(0xFFE6EBD9),
    inverseSurface = Color(0xFF23271F),
    inverseOnSurface = Color(0xFFF4F6EF),
    outline = Color(0xFF75796D),
    outlineVariant = Color(0xFFD5D9CC),
)

val DarkColors: ColorScheme = darkColorScheme(
    primary = Lime,
    onPrimary = OnLime,
    primaryContainer = Color(0xFF4A5212),
    onPrimaryContainer = Color(0xFFF4FDB8),
    inversePrimary = Olive,
    secondary = Color(0xFFC5CCB6),
    onSecondary = Color(0xFF2A3020),
    secondaryContainer = Color(0xFF2E3427),
    onSecondaryContainer = Color(0xFFE3E9D6),
    tertiary = Color(0xFFFFC65C),
    onTertiary = Color(0xFF3A2600),
    tertiaryContainer = Color(0xFF5A3F00),
    onTertiaryContainer = Color(0xFFFFDDA6),
    error = Color(0xFFFF7A66),
    onError = Color(0xFF3D0800),
    errorContainer = Color(0xFF7A1E10),
    onErrorContainer = Color(0xFFFFDAD3),
    background = Color(0xFF0B0B0C),
    onBackground = Color(0xFFF4F6EF),
    surface = Color(0xFF0B0B0C),
    onSurface = Color(0xFFF4F6EF),
    surfaceVariant = Color(0xFF31372B),
    onSurfaceVariant = Color(0xFF9AA190),
    surfaceDim = Color(0xFF0B0B0C),
    surfaceBright = Color(0xFF31372B),
    surfaceContainerLowest = Color(0xFF070708),
    surfaceContainerLow = Color(0xFF181B16),
    surfaceContainer = Color(0xFF1C1F19),
    surfaceContainerHigh = Color(0xFF23271F),
    surfaceContainerHighest = Color(0xFF2A2F25),
    inverseSurface = Color(0xFFF4F6EF),
    inverseOnSurface = Color(0xFF23271F),
    outline = Color(0xFF6E7566),
    outlineVariant = Color(0xFF31372B),
)

/** Money colours that are not roles: green in, orange out (not red/green, for colour-blind readers). */
object ChartColors {
    val IncomeLight = Color(0xFF10B981)
    val IncomeDark = Color(0xFF059669)
    val ExpenseLight = Color(0xFFF97316)
    val ExpenseDark = Color(0xFFEA580C)
    val Line = Color(0xFF3B82F6)
    val Warning = Color(0xFFEAB308)
}

/** Green and amber money text: the bright [ChartColors] are too faint to read on a light surface, so light mode deepens them. */
@Composable
fun incomeInk(): Color = if (MaterialTheme.colorScheme.surface.luminance() < 0.5f) ChartColors.IncomeLight else Color(0xFF047857)

@Composable
fun expenseInk(): Color = if (MaterialTheme.colorScheme.surface.luminance() < 0.5f) ChartColors.ExpenseLight else Color(0xFFC2410C)

@Composable
fun warningInk(): Color = if (MaterialTheme.colorScheme.surface.luminance() < 0.5f) ChartColors.Warning else Color(0xFF854D0E)

/** Category and tag accents by name (apps/web/src/lib/m3.ts ACCENT). */
val Accents: Map<String, Color> = mapOf(
    "violet" to Color(0xFF8B5CF6),
    "orange" to Color(0xFFF97316),
    "amber" to Color(0xFFEAB308),
    "blue" to Color(0xFF3B82F6),
    "green" to Color(0xFF10B981),
    "lime" to Color(0xFF84CC16),
    "pink" to Color(0xFFEC4899),
    "slate" to Color(0xFF64748B),
)

/** Needs are the blue of the net-worth line, wants the orange of expenses, as on the dashboard card. */
fun kindTint(kind: String): Color = when (kind) {
    "need" -> Accents.getValue("blue")
    "want" -> Accents.getValue("orange")
    else -> Accents.getValue("slate")
}

// The three see-through fills a tint becomes, so the same kind of thing is always the same strength.
/** A card or banner behind text. */
fun Color.tintSurface(): Color = copy(alpha = 0.16f)
/** An icon tile or a selected row. */
fun Color.tintIcon(): Color = copy(alpha = 0.2f)

/** A chosen chip or segment: lime with its dark ink in light mode, the olive container in dark (lime there is kept for the few loud things). */
@Composable
fun chosenColors(): Pair<Color, Color> = MaterialTheme.colorScheme.run {
    if (surface.luminance() < 0.5f) primaryContainer to onSurface else Lime to OnLime
}
