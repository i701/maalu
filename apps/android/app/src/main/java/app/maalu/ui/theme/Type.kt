package app.maalu.ui.theme

import androidx.compose.material3.ExperimentalMaterial3ExpressiveApi
import androidx.compose.material3.Typography
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.font.FontVariation
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.em
import androidx.compose.ui.unit.sp
import app.maalu.R

/** Sora, the redesign's face (the web's and the iOS app's too): one variable file, set to each weight the app asks for. */
val Sora = FontFamily(
    listOf(FontWeight.Light, FontWeight.Normal, FontWeight.Medium, FontWeight.SemiBold, FontWeight.Bold).map { w ->
        Font(R.font.sora, w, variationSettings = FontVariation.Settings(FontVariation.weight(w.weight)))
    },
)

/** Instrument Serif, for the big figures and the figures and names a sentence picks out: upright and italic. */
val InstrumentSerif = FontFamily(
    Font(R.font.instrument_serif, FontWeight.Normal),
    Font(R.font.instrument_serif_italic, FontWeight.Normal, FontStyle.Italic),
)

/** Iosevka, monospaced, for account numbers: the Nerd Font build cut down to printable ASCII, so it stays small. */
val Iosevka = FontFamily(Font(R.font.iosevka_mono, FontWeight.Medium))

/**
 * Material's scale in Sora, the emphasized styles too. Sora runs wider than Roboto, so the small sizes drop Material's open
 * tracking, and the big headings are drawn in a little, as on the web.
 */
@OptIn(ExperimentalMaterial3ExpressiveApi::class)
val MaaluTypography: Typography = Typography().run {
    fun TextStyle.tight() = copy(fontFamily = Sora, letterSpacing = (-0.02).em)
    fun TextStyle.flat() = copy(fontFamily = Sora, letterSpacing = 0.sp)
    Typography(
        displayLarge = displayLarge.tight(),
        displayMedium = displayMedium.tight(),
        displaySmall = displaySmall.tight(),
        headlineLarge = headlineLarge.tight(),
        headlineMedium = headlineMedium.tight(),
        headlineSmall = headlineSmall.tight(),
        titleLarge = titleLarge.flat(),
        titleMedium = titleMedium.flat(),
        titleSmall = titleSmall.flat(),
        bodyLarge = bodyLarge.flat(),
        bodyMedium = bodyMedium.flat(),
        bodySmall = bodySmall.flat(),
        labelLarge = labelLarge.flat(),
        labelMedium = labelMedium.flat(),
        labelSmall = labelSmall.flat(),
        displayLargeEmphasized = displayLargeEmphasized.tight(),
        displayMediumEmphasized = displayMediumEmphasized.tight(),
        displaySmallEmphasized = displaySmallEmphasized.tight(),
        headlineLargeEmphasized = headlineLargeEmphasized.tight(),
        headlineMediumEmphasized = headlineMediumEmphasized.tight(),
        headlineSmallEmphasized = headlineSmallEmphasized.tight(),
        titleLargeEmphasized = titleLargeEmphasized.flat(),
        titleMediumEmphasized = titleMediumEmphasized.flat(),
        titleSmallEmphasized = titleSmallEmphasized.flat(),
        bodyLargeEmphasized = bodyLargeEmphasized.flat(),
        bodyMediumEmphasized = bodyMediumEmphasized.flat(),
        bodySmallEmphasized = bodySmallEmphasized.flat(),
        labelLargeEmphasized = labelLargeEmphasized.flat(),
        labelMediumEmphasized = labelMediumEmphasized.flat(),
        labelSmallEmphasized = labelSmallEmphasized.flat(),
    )
}

/** For any amount: semibold, equal-width digits. */
val MoneyStyle = TextStyle(fontWeight = FontWeight.SemiBold, fontFeatureSettings = "tnum")
