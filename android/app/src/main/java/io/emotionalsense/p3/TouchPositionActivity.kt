package io.emotionalsense.p3

import android.app.Activity
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.widget.Button
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.SeekBar
import android.widget.TextView
import kotlin.math.min

/** Where the on-screen buttons sit (height, and the same distance from both sides), set over the overlay the game uses, in each key mode and in the menus. */
class TouchPositionActivity : Activity() {
    private lateinit var pad: TouchControlsOverlay
    private var mode = 0
    private var packedStyle = 0

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // full screen as SDL sets it for the game, so the sizes match
        @Suppress("DEPRECATION")
        window.decorView.systemUiVisibility = View.SYSTEM_UI_FLAG_FULLSCREEN or View.SYSTEM_UI_FLAG_HIDE_NAVIGATION or
            View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY or View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN or
            View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION or View.SYSTEM_UI_FLAG_LAYOUT_STABLE
        val prefs = getSharedPreferences(LauncherActivity.PREFS_NAME, MODE_PRIVATE)
        val style = when (prefs.getString("buttons", "auto")) {
            "xbox" -> TouchTable.BTN_XBOX
            "switch" -> TouchTable.BTN_NINTENDO
            "steamdeck" -> TouchTable.BTN_STEAMDECK
            "keyboard" -> TouchTable.BTN_KEYBOARD
            else -> TouchTable.BTN_PLAYSTATION
        }
        pad = TouchControlsOverlay(
            this, prefs.getString("touch_layout", "adaptive") ?: "adaptive", 0, style, prefs.getString("confirm", "auto") == "cross",
        )
        packedStyle = style shl 8
        pad.backdrop = ::drawPicture
        val sliders = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        fun slider(name: String, key: String, from: Int, to: Int, apply: (Int) -> Unit): SeekBar {
            val title = TextView(this).apply { setTextColor(Color.WHITE); textSize = 14f }
            fun show(v: Int) {
                apply(v)
                title.text = "$name: ${if (from < 0 && v > 0) "+" else ""}$v%" // i18n-ok
            }
            val bar = SeekBar(this).apply { min = from; max = to; progress = prefs.getInt(key, 0); contentDescription = name }
            bar.setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
                override fun onProgressChanged(s: SeekBar, v: Int, fromUser: Boolean) {
                    show(v)
                    prefs.edit().putInt(key, v).apply()
                }
                override fun onStartTrackingTouch(s: SeekBar) {}
                override fun onStopTrackingTouch(s: SeekBar) {}
            })
            show(bar.progress)
            sliders.addView(title)
            sliders.addView(bar, LinearLayout.LayoutParams(MATCH_PARENT, dp(28)))
            return bar
        }
        val height = slider(Txt.s(R.string.touch_position_height), "touch_height", 0, TouchControlsOverlay.MAX_RAISE) { pad.raise = it }
        val side = slider(Txt.s(R.string.touch_position_side), "touch_side", TouchControlsOverlay.MIN_SIDE, TouchControlsOverlay.MAX_SIDE) { pad.side = it }
        fun button(label: String, onClick: (Button) -> Unit) = Button(this).apply { text = label; isAllCaps = false; setOnClickListener { onClick(this@apply) } }
        fun modeName() = MODES.getOrNull(mode) ?: Txt.s(R.string.touch_position_menu)
        val row = LinearLayout(this).apply {
            gravity = Gravity.CENTER
            addView(button(modeName()) { mode = (mode + 1) % (MODES.size + 1); showMode(); it.text = modeName() })
            addView(button(Txt.s(R.string.touch_position_default)) { height.progress = 0; side.progress = 0 })
            addView(button(Txt.s(R.string.touch_position_done)) { finish() })
        }
        val panel = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Color.argb(200, 24, 24, 30))
            setPadding(dp(12), dp(4), dp(12), 0)
            addView(sliders, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
            addView(row, LinearLayout.LayoutParams(MATCH_PARENT, dp(44)))
        }
        setContentView(FrameLayout(this).apply {
            setBackgroundColor(Color.BLACK)
            addView(pad, FrameLayout.LayoutParams(MATCH_PARENT, MATCH_PARENT))
            addView(panel, FrameLayout.LayoutParams(dp(300), WRAP_CONTENT, Gravity.TOP or Gravity.CENTER_HORIZONTAL))      // over the lane, above the fans
        })
        showMode()
    }

    private fun dp(v: Int) = (v * resources.displayMetrics.density).toInt()

    private fun showMode() {
        val scene = if (mode < MODES.size) TouchTable.SCENE_GAMEPLAY_ACTIVE or (mode shl 4) or (1 shl 7) else TouchTable.SCENE_SONG_SELECT
        pad.updateContext(scene or packedStyle or TouchTable.VALID_BIT or TouchTable.V2_MARKER)
    }

    /** The game's 480x272 picture and its lane, where they are on this screen. */
    private fun drawPicture(c: Canvas) {
        val w = pad.width.toFloat()
        val h = pad.height.toFloat()
        val s = min(w / 480f, h / 272f)
        val p = Paint().apply { color = Color.rgb(26, 28, 38) }
        c.drawRect((w - 480f * s) / 2f, (h - 272f * s) / 2f, (w + 480f * s) / 2f, (h + 272f * s) / 2f, p)
        p.color = Color.rgb(12, 12, 16)
        c.drawRect(w / 2f - 70f * s, (h - 272f * s) / 2f, w / 2f + 70f * s, (h + 272f * s) / 2f, p)
    }

    private companion object {
        val MODES = listOf("4T", "6T", "3.2T", "4.2T", "6.2T")
    }
}
