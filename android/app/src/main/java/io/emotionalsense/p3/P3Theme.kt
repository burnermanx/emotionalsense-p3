package io.emotionalsense.p3

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Typeface
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

/**
 * Dark Stage & Neon palette matching the PC launcher's es_theme.py.
 */
object P3Colors {
    val Bg = Color(0xFF050709)
    val Surface = Color(0xFF10151C)
    val SurfaceFrosted = Color(0xCC0D1218)
    val SurfaceBorder = Color(0xFF2D3946)
    val TextPrimary = Color(0xFFF0F4F6)
    val TextSecondary = Color(0xFF9AA4AE)
    val Green = Color(0xFF26D660)
    val GreenDark = Color(0xFF189A44)
    val Cyan = Color(0xFF28D6FF)
    val Magenta = Color(0xFFFF36A8)
    val Amber = Color(0xFFF59E0B)
    val Purple = Color(0xFFA855F7)
    val Error = Color(0xFFFF5A6E)
    val OnAccentDark = Color(0xFF041008)
}

@Composable
fun P3ComposeTheme(content: @Composable () -> Unit) {
    val scheme = darkColorScheme(
        primary = P3Colors.Green,
        onPrimary = P3Colors.OnAccentDark,
        secondary = P3Colors.Cyan,
        onSecondary = P3Colors.OnAccentDark,
        tertiary = P3Colors.Magenta,
        background = P3Colors.Bg,
        surface = P3Colors.Surface,
        onBackground = P3Colors.TextPrimary,
        onSurface = P3Colors.TextPrimary,
        outline = P3Colors.SurfaceBorder,
        error = P3Colors.Error,
    )
    MaterialTheme(colorScheme = scheme, content = content)
}

/**
 * Loads optional launcher visual assets staged by Gradle (`theme/bg.png`, `fonts/Exo2-Italic.ttf`).
 * Falls back gracefully if an asset is absent.
 */
class P3Assets(context: Context) {
    val bgBitmap: Bitmap? = runCatching {
        context.assets.open("theme/bg.png").use { BitmapFactory.decodeStream(it) }
    }.getOrNull()

    val wordmarkTypeface: Typeface? = runCatching {
        Typeface.createFromAsset(context.assets, "fonts/Exo2-Italic.ttf")
    }.getOrNull()
}
