package app.maalu.ui.components

import androidx.compose.ui.graphics.luminance
import androidx.compose.material3.MaterialTheme
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.BoxScope
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.background
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.graphics.ImageShader
import androidx.compose.ui.graphics.ShaderBrush
import androidx.compose.ui.graphics.TileMode
import androidx.compose.ui.graphics.asImageBitmap

/** Fine grey noise, made once and tiled: the redesign's grain. */
internal val Grain: ShaderBrush by lazy {
    val side = 128
    val random = java.util.Random(7)
    val pixels = IntArray(side * side) { val v = random.nextInt(256); android.graphics.Color.rgb(v, v, v) }
    val bitmap = android.graphics.Bitmap.createBitmap(pixels, side, side, android.graphics.Bitmap.Config.ARGB_8888)
    ShaderBrush(ImageShader(bitmap.asImageBitmap(), TileMode.Repeated, TileMode.Repeated))
}

/**
 * The page behind every screen: a fine grain over the solid, neutral page colour. Green belongs to the cards in the redesign and
 * never reaches the page, not even as a glow. [dark] is the theme in use, which can differ from the phone's.
 */
@Composable
fun HeaderWash(dark: Boolean) {
    Box(Modifier.fillMaxSize().drawBehind { drawRect(Grain, alpha = if (dark) 0.02f else 0.015f) })
}

/** A full-screen page of its own (a form's window) on the same backdrop as the app's pages. Its Scaffold's container is transparent. */
@Composable
fun BackdropPage(content: @Composable BoxScope.() -> Unit) {
    // the theme in use, which can differ from the phone's
    val dark = MaterialTheme.colorScheme.surface.luminance() < 0.5f
    Box(Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background)) {
        HeaderWash(dark)
        content()
    }
}
