package io.emotionalsense.p3

import android.graphics.RectF

/**
 * Data for the Gestures touch mode (round 62): the game context word, the touch areas of each screen in PSP
 * coordinates (480x272) and which keys each key mode uses. Everything here is a table or a pure function, so
 * the overlay holds no screen geometry of its own. Measured on captures of kr100 (see docs/android-touch.md).
 */
object TouchTable {
    const val PSP_W = 480f
    const val PSP_H = 272f

    // ---- the context word of GameActivity.nativeGetTouchContext (game/host.c) ----
    fun scene(ctx: Int) = ctx and 0xFF
    fun style(ctx: Int) = (ctx shr 8) and 0xF
    fun playing(ctx: Int) = ctx and (1 shl 12) != 0
    fun paused(ctx: Int) = ctx and (1 shl 13) != 0
    fun cross(ctx: Int) = ctx and (1 shl 14) != 0
    /** 0 none, 1 the host's yes/no box (exit, restart), 2 its options dialog (game/exit_dialog.c). */
    fun hostDialog(ctx: Int) = (ctx shr 15) and 3
    fun twoT(style: Int) = style in 2..4   // 3.2T, 4.2T, 6.2T: the analog stick is part of the chart

    const val SCENE_TITLE = 1     // title and PLAY MODE SELECT
    const val SCENE_LIST = 2      // song list (FREE STYLE...)

    // ---- touch areas, PSP coordinates (l, t, r, b) ----
    class Area(val l: Float, val t: Float, val r: Float, val b: Float) {
        fun toView(g: RectF, s: Float) = RectF(g.left + l * s, g.top + t * s, g.left + r * s, g.top + b * s)
    }

    /** Song list: the yellow arrows (left, right), L1 and R1 at the top right, the "SELECT Change Trax" strip, the central disc. */
    val LIST_ARROW_L = Area(18f, 112f, 56f, 162f)
    val LIST_ARROW_R = Area(424f, 112f, 462f, 162f)
    val LIST_L1 = Area(316f, 10f, 358f, 32f)
    val LIST_R1 = Area(438f, 10f, 476f, 32f)
    val LIST_SELECT = Area(190f, 246f, 300f, 270f)
    val LIST_DISC = Area(150f, 70f, 300f, 220f)

    /** The title's own hint "Press [SELECT] for options" (drawn by the host, top left): a tap opens the options dialog. */
    val TITLE_OPTIONS = Area(0f, 6f, 150f, 34f)

    /** PAUSE and GAME OVER: the speed frame's L1 and R1 pills. */
    val PAUSE_L1 = Area(56f, 134f, 100f, 162f)
    val PAUSE_R1 = Area(182f, 134f, 226f, 162f)

    // ---- the song screen ----
    /** The lanes sit between these x (PSP); the keyboard uses the strips outside them (measured: 4T lane 176..306). */
    const val LANE_L = 170f
    const val LANE_R = 310f

    enum class Key(val bit: Int, val slot: Int, val right: Boolean, val gray: Boolean) {
        LEFT(0x0080, 0, false, true), UP(0x0010, 1, false, false), RIGHT(0x0020, 2, false, true),
        SQUARE(0x8000, 0, true, true), TRIANGLE(0x1000, 1, true, false), CIRCLE(0x2000, 2, true, true)
    }

    /** Keys read as notes in each key mode (ES_STYLE_BYTE), measured by mashing each button through a whole song. */
    val STYLE_KEYS: Map<Int, List<Key>> = mapOf(
        0 to listOf(Key.LEFT, Key.UP, Key.TRIANGLE, Key.CIRCLE),
        1 to listOf(Key.LEFT, Key.UP, Key.RIGHT, Key.SQUARE, Key.TRIANGLE, Key.CIRCLE),
        2 to listOf(Key.LEFT, Key.UP, Key.RIGHT, Key.SQUARE, Key.TRIANGLE, Key.CIRCLE),
        3 to listOf(Key.LEFT, Key.UP, Key.TRIANGLE, Key.CIRCLE),
        4 to listOf(Key.LEFT, Key.UP, Key.RIGHT, Key.SQUARE, Key.TRIANGLE, Key.CIRCLE)
    )

    /** A key is a tall rectangle, these fractions of its strip's width and height. */
    const val KEY_W = 0.28f
    const val KEY_H = 0.34f

    /** Space between neighbouring keys (dp), kept small so two fingers' worth of keys stay close: this gap is the "between keys"
     *  zone that presses both (round 62 first had 52 dp up-down and 61 dp left-right, then the user asked for closer keys). */
    const val KEY_GAP_DP = 24f

    /** The gap between two neighbouring keys presses both; the slack (px) lets a finger on the gap's edge still count. */
    const val GAP_SLACK_PX = 3f
}

/**
 * The touch style, one word in <files>/touch_style.txt: the launcher's "Controle de toque" option and the overlay's
 * top switch are the same setting. A file, not SharedPreferences, because the game runs in another process and
 * preferences are not shared between processes. Android only.
 */
object TouchStyle {
    const val PAD = "pad"          // the layout from before
    const val MIXED = "mixed"      // the pad outside a song, the touch keyboard while it plays (default)
    const val GESTURES = "gestures"

    private fun file(ctx: android.content.Context) = java.io.File(ctx.filesDir, "touch_style.txt")

    fun read(ctx: android.content.Context): String =
        try { file(ctx).readText().trim().takeIf { it == PAD || it == GESTURES } ?: MIXED } catch (_: Exception) { MIXED }

    fun write(ctx: android.content.Context, v: String) {
        try { file(ctx).writeText(v) } catch (_: Exception) {}
    }
}
