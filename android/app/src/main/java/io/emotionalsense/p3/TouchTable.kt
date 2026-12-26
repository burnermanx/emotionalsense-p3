package io.emotionalsense.p3

import android.content.Context
import java.io.File

/**
 * Shared constants and V2/V1 decoder for the adaptive touch overlay context
 * returned by GameActivity.nativeGetTouchContext() (game/host.c).
 */
object TouchTable {
    const val PSP_W = 480f
    const val PSP_H = 272f

    // Scene kinds (bits 0..3 in V2)
    const val SCENE_MENU_GENERAL = 0
    const val SCENE_BOOT_OR_TITLE = 1
    const val SCENE_SONG_SELECT = 2
    const val SCENE_GAMEPLAY_ACTIVE = 3
    const val SCENE_GAMEPLAY_PAUSED = 4
    const val SCENE_HOST_DIALOG_CONFIRM = 5
    const val SCENE_HOST_DIALOG_OPTIONS = 6
    const val SCENE_RESULT = 7
    const val SCENE_MISSION = 8
    const val SCENE_LOUNGE = 9
    const val SCENE_CALIB_TAP = 10     // a calibration stage that only takes taps (game/calib.c)
    const val SCENE_CALIB_DIALOG = 11  // the calibration's own screens
    const val SCENE_CALIB_TEST = 12    // its test stage: the gameplay layout plus a cancel button
    const val SCENE_CALIB_WAIT = 13    // a measuring stage still loading: the same buttons

    // Key modes (ES_STYLE_BYTE, bits 4..6 in V2)
    const val MODE_4T = 0
    const val MODE_6T = 1
    const val MODE_32T = 2
    const val MODE_42T = 3
    const val MODE_62T = 4

    fun isTwoT(mode: Int): Boolean = mode in MODE_32T..MODE_62T

    // Button glyph styles (bits 8..10 in V2, matching Metro overlay)
    const val BTN_PLAYSTATION = 0
    const val BTN_XBOX = 1
    const val BTN_NINTENDO = 2
    const val BTN_KEYBOARD = 3
    const val BTN_STEAMDECK = 4

    const val V2_MARKER = 1 shl 17
    const val VALID_BIT = 1 shl 12

    data class TouchContext(
        val valid: Boolean,
        val sceneKind: Int,
        val keyMode: Int,
        val showManualFever: Boolean,
        val btnStyle: Int,
        val confirmSwap: Boolean
    )

    /**
     * Decodes a packed context word from either V2 (bit 17 set) or legacy V1
     * game modules (so an older installed game module still works cleanly).
     */
    fun decodeContext(raw: Int, fallbackStyle: Int, fallbackSwap: Boolean): TouchContext {
        if (raw < 0) {
            return TouchContext(false, SCENE_BOOT_OR_TITLE, MODE_4T, false, fallbackStyle, fallbackSwap)
        }
        if ((raw and V2_MARKER) != 0) {
            val valid = (raw and VALID_BIT) != 0
            return TouchContext(
                valid = valid,
                sceneKind = raw and 0xF,
                keyMode = (raw shr 4) and 0x7,
                showManualFever = ((raw shr 7) and 1) != 0,
                btnStyle = (raw shr 8) and 0x7,
                confirmSwap = ((raw shr 11) and 1) != 0
            )
        }
        // Legacy V1 layout: bits 0-7 scene, 8-11 style, 12 playing, 13 paused, 14 cross, 15-16 dialog
        val sc = raw and 0xFF
        val mode = (raw shr 8) and 0xF
        val playing = (raw and (1 shl 12)) != 0
        val paused = (raw and (1 shl 13)) != 0
        val cross = (raw and (1 shl 14)) != 0
        val dlg = (raw shr 15) and 3
        val kind = when {
            dlg == 2 -> SCENE_HOST_DIALOG_OPTIONS
            dlg == 1 -> SCENE_HOST_DIALOG_CONFIRM
            playing -> SCENE_GAMEPLAY_ACTIVE
            paused -> SCENE_GAMEPLAY_PAUSED
            sc == 1 -> SCENE_BOOT_OR_TITLE
            sc == 2 -> SCENE_SONG_SELECT
            sc == 4 -> SCENE_RESULT
            sc == 6 -> SCENE_MISSION
            sc == 9 -> SCENE_LOUNGE
            else -> SCENE_MENU_GENERAL
        }
        return TouchContext(
            valid = true,
            sceneKind = kind,
            keyMode = mode.coerceIn(MODE_4T, MODE_62T),
            showManualFever = playing,
            btnStyle = fallbackStyle,
            confirmSwap = if (playing) false else cross
        )
    }

    /**
     * Migrates the legacy <files>/touch_style.txt ("pad" / "mixed" / "gestures")
     * to the new touch_layout preference ("adaptive" / "classic") and removes the old file.
     */
    fun migrateLegacyTouchLayout(ctx: Context): String {
        val f = File(ctx.filesDir, "touch_style.txt")
        if (!f.isFile) return "adaptive"
        val legacy = runCatching { f.readText().trim() }.getOrDefault("")
        runCatching { f.delete() }
        return if (legacy == "pad") "classic" else "adaptive"
    }
}
