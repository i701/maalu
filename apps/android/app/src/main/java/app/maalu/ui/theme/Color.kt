package app.maalu.ui.theme

import androidx.compose.ui.graphics.luminance
import androidx.compose.runtime.Composable
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ColorScheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.ui.graphics.Color

// The mobile redesign's palette, re-based on the five-colour board (2026-12-19): Starked #F7F7F7 off-white, Tuatara #373634
// warm charcoal, Venom #DCEB7D the accent, Mint Refresh #EEF3E1 pale green, and Black #000000. Light mode sits on a Starked
// page with white cards and Tuatara as ink; dark mode sits on Black and steps up through the Tuatara greys.
// Light mode can't use Venom as primary, since venom text on a light page is unreadable: there primary is the deep olive and
// Venom is the container (chosen chips, the bright tile).

/** The palette's named colours. */
val Starked = Color(0xFFF7F7F7)
val Tuatara = Color(0xFF373634)
val Venom = Color(0xFFDCEB7D)
val MintRefresh = Color(0xFFEEF3E1)
val PaletteBlack = Color(0xFF000000)

/** The accent, exactly the board's yellow-green. */
val Lime = Venom
/** Venom's hue deepened until white text on it passes 4.5:1 (6.5:1): the light primary. */
val Olive = Color(0xFF58630F)
/** Ink on venom: the board's Tuatara. */
val OnLime = Tuatara
/**
 * Venom's in-between step, halfway from [Lime] to the ramp's deep #9CB11B: a venom that still reads as venom but stands off
 * the pale light stage. Under [OnLime] ink (6.3:1).
 */
val LimeMid = Color(0xFFB0C71F)

val LightColors: ColorScheme = lightColorScheme(
    primary = Olive,
    onPrimary = Color(0xFFFFFFFF),
    primaryContainer = Venom,
    onPrimaryContainer = OnLime,
    inversePrimary = Venom,
    secondary = Color(0xFF5E6255),
    onSecondary = Color(0xFFFFFFFF),
    secondaryContainer = Color(0xFFDDE6C8),
    onSecondaryContainer = Color(0xFF1F2415),
    tertiary = Color(0xFF8A5600),
    onTertiary = Color(0xFFFFFFFF),
    tertiaryContainer = Color(0xFFFFDDB0),
    onTertiaryContainer = Color(0xFF2C1700),
    // the palette's coral, deepened until it reads on white (5.7:1), and its pale tint
    error = Color(0xFFB4402F),
    onError = Color(0xFFFFFFFF),
    errorContainer = Color(0xFFFFD9CC),
    onErrorContainer = Color(0xFF5C1A10),
    // starked page, white stage, cards and bottom bar, mint for the soft fills inside them
    background = Starked,
    onBackground = Tuatara,
    surface = Starked,
    onSurface = Tuatara,
    surfaceVariant = Color(0xFFE3E9D5),
    onSurfaceVariant = Color(0xFF615F58),
    surfaceDim = Color(0xFFE4E4E2),
    surfaceBright = Color(0xFFFFFFFF),
    surfaceContainerLowest = Color(0xFFFFFFFF),
    surfaceContainerLow = Color(0xFFFFFFFF),
    surfaceContainer = Color(0xFFFFFFFF),
    surfaceContainerHigh = MintRefresh,
    surfaceContainerHighest = Color(0xFFE3E9D5),
    inverseSurface = Tuatara,
    inverseOnSurface = Starked,
    outline = Color(0xFF7C7A73),
    outlineVariant = Color(0xFFD6DBCB),
)

val DarkColors: ColorScheme = darkColorScheme(
    primary = Venom,
    onPrimary = Tuatara,
    primaryContainer = Color(0xFF48511B),
    onPrimaryContainer = MintRefresh,
    inversePrimary = Olive,
    secondary = Color(0xFFC9C5B9),
    onSecondary = Tuatara,
    secondaryContainer = Color(0xFF302F2C),
    onSecondaryContainer = MintRefresh,
    tertiary = Color(0xFFFFC65C),
    onTertiary = Color(0xFF3A2600),
    tertiaryContainer = Color(0xFF5A3F00),
    onTertiaryContainer = Color(0xFFFFDDA6),
    error = Color(0xFFFF7A66),
    onError = Color(0xFF3D0800),
    errorContainer = Color(0xFF7A1E10),
    onErrorContainer = Color(0xFFFFDAD3),
    // black page, stepping up through the tuatara greys
    background = PaletteBlack,
    onBackground = Starked,
    surface = PaletteBlack,
    onSurface = Starked,
    surfaceVariant = Color(0xFF34322F),
    onSurfaceVariant = Color(0xFFAAA7A1),
    surfaceDim = PaletteBlack,
    surfaceBright = Tuatara,
    surfaceContainerLowest = PaletteBlack,
    surfaceContainerLow = Color(0xFF141312),
    surfaceContainer = Color(0xFF1D1C1A),
    surfaceContainerHigh = Color(0xFF292826),
    surfaceContainerHighest = Tuatara,
    inverseSurface = Starked,
    inverseOnSurface = Tuatara,
    outline = Color(0xFF8A8781),
    outlineVariant = Color(0xFF3D3B38),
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

/** A chosen chip or segment: venom with its dark ink in light mode, the olive container in dark (venom there is kept for the few loud things). */
@Composable
fun chosenColors(): Pair<Color, Color> = MaterialTheme.colorScheme.run {
    if (surface.luminance() < 0.5f) primaryContainer to onSurface else Lime to OnLime
}
