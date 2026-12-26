package io.emotionalsense.p3

import android.view.KeyEvent

/**
 * Keyboard map (round 53): the same text as launcher/es_keymap.py and psprecomp/src/window.c ("cross=z,circle=x":
 * only what differs from the default; key names as SDL names them). Escape, F9, F11 and F12 are reserved, a key another
 * action holds swaps places, only the triggers may have no key.
 */
object Keymap {
    val ACTIONS = listOf(
        "up", "down", "left", "right", "cross", "circle", "square", "triangle", "l", "r",
        "start", "select", "stick_left", "stick_right", "trigger_left", "trigger_right"
    )
    /** The PSP symbols for the d-pad and the faces; the names of the sticks and triggers follow the system language (launcher/locales keymap.action.*). */
    val LABELS get() = listOf(
        "↑", "↓", "←", "→", "×", "○", "□", "△", "L", "R",
        "START", "SELECT", Txt.s(R.string.km_stick_left), Txt.s(R.string.km_stick_right), Txt.s(R.string.km_trigger_left), Txt.s(R.string.km_trigger_right)
    )
    val DEFAULTS = mapOf(
        "up" to "Up", "down" to "Down", "left" to "Left", "right" to "Right", "cross" to "z", "circle" to "x",
        "square" to "a", "triangle" to "s", "l" to "q", "r" to "w", "start" to "Return", "select" to "Backspace",
        "stick_left" to "Left Shift", "stick_right" to "Right Shift", "trigger_left" to "none", "trigger_right" to "none"
    )
    private val RESERVED = setOf("escape", "f9", "f11", "f12")

    fun parse(spec: String?): MutableMap<String, String> {
        val m = DEFAULTS.toMutableMap()
        for (pair in (spec ?: "").split(",")) {
            val i = pair.indexOf('=')
            if (i > 0 && pair.substring(0, i).trim() in m) set(m, pair.substring(0, i).trim(), pair.substring(i + 1))
        }
        return m
    }

    fun serialize(m: Map<String, String>): String =
        ACTIONS.filter { (m[it] ?: DEFAULTS[it]) != DEFAULTS[it] }.joinToString(",") { "$it=${m[it]}" }

    fun normalize(spec: String?): String = serialize(parse(spec))

    private fun canon(k: String): String {
        val s = k.trim()
        return if (s.length == 1) s.lowercase() else if (s.equals("none", true)) "none" else s
    }

    /** true when the key was taken; false for a reserved, unknown or unbindable key. */
    fun set(m: MutableMap<String, String>, action: String, key: String): Boolean {
        val k = canon(key)
        if (action !in DEFAULTS || k.isEmpty() || k.contains(',') || k.contains('=') || k.lowercase() in RESERVED) return false
        if (k == "none" && action != "trigger_left" && action != "trigger_right") return false
        if (k != "none") for (o in ACTIONS) if (o != action && m[o].equals(k, true)) m[o] = m[action] ?: DEFAULTS[o]!!
        m[action] = k
        return true
    }

    /** The SDL name of an Android key code (the table of SDL_androidkeyboard.c), null when SDL has none. */
    fun nameOf(code: Int): String? {
        if (code in KeyEvent.KEYCODE_A..KeyEvent.KEYCODE_Z) return ('a' + (code - KeyEvent.KEYCODE_A)).toString()
        if (code in KeyEvent.KEYCODE_0..KeyEvent.KEYCODE_9) return ('0' + (code - KeyEvent.KEYCODE_0)).toString()
        if (code in KeyEvent.KEYCODE_F1..KeyEvent.KEYCODE_F12) return "F" + (code - KeyEvent.KEYCODE_F1 + 1)
        if (code in KeyEvent.KEYCODE_NUMPAD_0..KeyEvent.KEYCODE_NUMPAD_9) return "Keypad " + (code - KeyEvent.KEYCODE_NUMPAD_0)
        return when (code) {
            KeyEvent.KEYCODE_ENTER -> "Return"
            KeyEvent.KEYCODE_NUMPAD_ENTER -> "Keypad Enter"
            KeyEvent.KEYCODE_ESCAPE -> "Escape"
            KeyEvent.KEYCODE_DEL -> "Backspace"
            KeyEvent.KEYCODE_FORWARD_DEL -> "Delete"
            KeyEvent.KEYCODE_TAB -> "Tab"
            KeyEvent.KEYCODE_SPACE -> "Space"
            KeyEvent.KEYCODE_DPAD_UP -> "Up"
            KeyEvent.KEYCODE_DPAD_DOWN -> "Down"
            KeyEvent.KEYCODE_DPAD_LEFT -> "Left"
            KeyEvent.KEYCODE_DPAD_RIGHT -> "Right"
            KeyEvent.KEYCODE_PAGE_UP -> "PageUp"
            KeyEvent.KEYCODE_PAGE_DOWN -> "PageDown"
            KeyEvent.KEYCODE_MOVE_HOME -> "Home"
            KeyEvent.KEYCODE_MOVE_END -> "End"
            KeyEvent.KEYCODE_INSERT -> "Insert"
            KeyEvent.KEYCODE_SHIFT_LEFT -> "Left Shift"
            KeyEvent.KEYCODE_SHIFT_RIGHT -> "Right Shift"
            KeyEvent.KEYCODE_CTRL_LEFT -> "Left Ctrl"
            KeyEvent.KEYCODE_CTRL_RIGHT -> "Right Ctrl"
            KeyEvent.KEYCODE_ALT_LEFT -> "Left Alt"
            KeyEvent.KEYCODE_ALT_RIGHT -> "Right Alt"
            KeyEvent.KEYCODE_CAPS_LOCK -> "CapsLock"
            KeyEvent.KEYCODE_PERIOD -> "."
            KeyEvent.KEYCODE_SLASH -> "/"
            KeyEvent.KEYCODE_SEMICOLON -> ";"
            KeyEvent.KEYCODE_APOSTROPHE -> "'"
            KeyEvent.KEYCODE_LEFT_BRACKET -> "["
            KeyEvent.KEYCODE_RIGHT_BRACKET -> "]"
            KeyEvent.KEYCODE_BACKSLASH -> "\\"
            KeyEvent.KEYCODE_MINUS -> "-"
            KeyEvent.KEYCODE_GRAVE -> "`"
            KeyEvent.KEYCODE_NUMPAD_ADD -> "Keypad +"
            KeyEvent.KEYCODE_NUMPAD_SUBTRACT -> "Keypad -"
            KeyEvent.KEYCODE_NUMPAD_MULTIPLY -> "Keypad *"
            KeyEvent.KEYCODE_NUMPAD_DIVIDE -> "Keypad /"
            KeyEvent.KEYCODE_NUMPAD_DOT -> "Keypad ."
            else -> null           // comma and equals cannot be written in the text; gamepad and media keys are not keyboard keys
        }
    }
}
