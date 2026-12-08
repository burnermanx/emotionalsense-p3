package io.emotionalsense.p3

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Path
import android.graphics.PixelFormat
import android.graphics.PorterDuff
import android.graphics.RectF
import android.os.SystemClock
import android.util.AttributeSet
import android.util.Log
import android.view.MotionEvent
import android.view.SurfaceHolder
import android.view.SurfaceView
import android.view.View
import kotlin.math.abs
import kotlin.math.cos
import kotlin.math.hypot
import kotlin.math.sin

class TouchControlsOverlay @JvmOverloads constructor(
    context: Context,
    attrs: AttributeSet? = null
) : SurfaceView(context, attrs), SurfaceHolder.Callback {

    // The controls live on their own surface above the game's (media overlay), drawn by the CPU, not
    // in the activity window: on the Zenfone Max Pro M1 (Adreno 512, Android 12) every GPU-drawn
    // buffer of this process's UI (the window, then a hardware canvas) came out one with the controls
    // and one empty, so the pad blinked or vanished until a touch changed it. A software canvas does
    // not. To keep its cost off the game, the surface is half the view's size (the compositor scales
    // it) and is drawn again only when what it shows changes.
    init {
        setZOrderMediaOverlay(true)
        holder.setFormat(PixelFormat.TRANSLUCENT)
        holder.addCallback(this)
    }

    private var renderQueued = false
    private var renderForced = false
    private var lastRendered = ""
    private val renderTask = Runnable {
        renderQueued = false
        renderNow()
    }

    /** Coalesced redraw on the UI thread; without [force] it is skipped when the picture would not change. */
    private fun requestRender(force: Boolean = false) {
        if (force) renderForced = true
        if (renderQueued) return
        renderQueued = true
        post(renderTask)
    }

    private fun renderNow() {
        val h = holder
        if (!h.surface.isValid || width <= 0) return
        val key = "$width x $height $padEnabled $style ${activePointers.values.toSortedSet()} ${(sliderPos * 16f).toInt()}" +
            (if (style != TouchStyle.PAD) " $ctx $lastButtons ${(analogPos * 16f).toInt()}" else "")
        if (!renderForced && key == lastRendered) return
        val canvas = try {
            h.lockCanvas()
        } catch (e: Exception) {
            null
        } ?: return
        try {
            canvas.drawColor(Color.TRANSPARENT, PorterDuff.Mode.CLEAR)
            val s = canvas.width.toFloat() / width.toFloat()
            canvas.scale(s, s)
            drawControls(canvas)
            lastRendered = key
            renderForced = false
        } finally {
            h.unlockCanvasAndPost(canvas)
        }
    }

    override fun surfaceCreated(holder: SurfaceHolder) {
        note("own surface created")
        requestRender(true)
    }

    override fun surfaceChanged(holder: SurfaceHolder, format: Int, width: Int, height: Int) {
        requestRender(true)
    }

    override fun surfaceDestroyed(holder: SurfaceHolder) {
        removeCallbacks(renderTask)
        renderQueued = false
    }

    companion object {
        const val PSP_CTRL_SELECT = 0x0001
        const val PSP_CTRL_START = 0x0008
        const val PSP_CTRL_UP = 0x0010
        const val PSP_CTRL_RIGHT = 0x0020
        const val PSP_CTRL_DOWN = 0x0040
        const val PSP_CTRL_LEFT = 0x0080
        const val PSP_CTRL_LTRIGGER = 0x0100
        const val PSP_CTRL_RTRIGGER = 0x0200
        const val PSP_CTRL_TRIANGLE = 0x1000
        const val PSP_CTRL_CIRCLE = 0x2000
        const val PSP_CTRL_CROSS = 0x4000
        const val PSP_CTRL_SQUARE = 0x8000
    }

    private enum class Action {
        BUTTON,
        ANALOG_SLIDER,
        TOGGLE_VISIBILITY,
        OPEN_SETTINGS
    }

    private data class Control(
        val id: String,
        val label: String,
        val action: Action,
        val bit: Int,
        val accentColor: Int,
        val isRound: Boolean,
        val rect: RectF = RectF(),
        val hitRect: RectF = RectF()
    )

    var onStateChanged: ((buttons: Int, lx: Int, ly: Int, triggers: Int) -> Unit)? = null
    var onSettingsClicked: (() -> Unit)? = null

    private var padEnabled = true
    // Gestures mode (round 62): swipes and taps drive the menus, a touch keyboard plays the song. PAD (false) is the
    // layout from before, untouched. Kept between sessions: it is an overlay state, not a launcher option.
    // Three styles, shared with the launcher's "Controle de toque" through TouchStyle: pad (the layout from before),
    // mixed (the pad outside a song, the touch keyboard while it plays) and gestures.
    private var style = TouchStyle.read(context)
    private val gestures get() = style == TouchStyle.GESTURES
    private val mixed get() = style == TouchStyle.MIXED
    /** The touch keyboard is up: in a song, in mixed and gestures styles. */
    private fun keyboardUp() = padEnabled && style != TouchStyle.PAD && TouchTable.playing(ctx)
    /** The pad's buttons are live: always in pad, outside a song in mixed. */
    private fun padLive() = style == TouchStyle.PAD || (mixed && !TouchTable.playing(ctx))
    private val activePointers = HashMap<Int, String>()
    private var lastButtons = -1
    private var lastLx = -1
    private var lastLy = -1
    private var lastTriggers = -1

    // The analog slider (PSP stick, left/right only): the pointer that grabbed it and its position,
    // -1 (full left) .. 1 (full right). It follows that finger even outside the track.
    private var sliderPointer = -1
    private var sliderPos = 0f

    private val controls = listOf(
        Control("L", "L", Action.BUTTON, PSP_CTRL_LTRIGGER, Color.WHITE, isRound = false),
        Control("R", "R", Action.BUTTON, PSP_CTRL_RTRIGGER, Color.WHITE, isRound = false),
        Control("SELECT", "SELECT", Action.BUTTON, PSP_CTRL_SELECT, Color.LTGRAY, isRound = false),
        Control("START", "START", Action.BUTTON, PSP_CTRL_START, Color.LTGRAY, isRound = false),
        Control("UP", "▲", Action.BUTTON, PSP_CTRL_UP, Color.WHITE, isRound = false),
        Control("DOWN", "▼", Action.BUTTON, PSP_CTRL_DOWN, Color.WHITE, isRound = false),
        Control("LEFT", "◄", Action.BUTTON, PSP_CTRL_LEFT, Color.WHITE, isRound = false),
        Control("RIGHT", "►", Action.BUTTON, PSP_CTRL_RIGHT, Color.WHITE, isRound = false),
        Control("AX", "", Action.ANALOG_SLIDER, 0, Color.parseColor("#FF7A59"), isRound = false),
        Control("TRI", "△", Action.BUTTON, PSP_CTRL_TRIANGLE, Color.parseColor("#4CD9A6"), isRound = true),
        Control("CIR", "○", Action.BUTTON, PSP_CTRL_CIRCLE, Color.parseColor("#F06A6A"), isRound = true),
        Control("CRO", "✕", Action.BUTTON, PSP_CTRL_CROSS, Color.parseColor("#6BA8FF"), isRound = true),
        Control("SQU", "□", Action.BUTTON, PSP_CTRL_SQUARE, Color.parseColor("#D678E8"), isRound = true),
        Control("TOGGLE", "PAD", Action.TOGGLE_VISIBILITY, 0, Color.LTGRAY, isRound = false),
        Control("SETTINGS", "⚙", Action.OPEN_SETTINGS, 0, Color.LTGRAY, isRound = false),
        Control("GSTART", "START", Action.BUTTON, PSP_CTRL_START, Color.LTGRAY, isRound = false)   // Gestures mode only
    )

    private val fillPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.FILL }
    private val strokePaint = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.STROKE }
    private val gearPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.STROKE }
    private val textPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        textAlign = Paint.Align.CENTER
        isFakeBoldText = true
    }

    fun setPadEnabled(enabled: Boolean) {
        if (padEnabled == enabled) return
        padEnabled = enabled
        if (!enabled) {
            activePointers.clear()
            emitState()
        }
        layoutControls(width.toFloat(), height.toFloat())
        requestRender()
        startCtxPoll()
    }

    // Lifecycle events log themselves (logcat tag EmotionalSense: "overlay: ...") and ask for a full render.
    private fun note(what: String) {
        Log.i("EmotionalSense", "overlay: $what (${width}x$height, visibility $visibility, pad $padEnabled, style $style, ctx $ctx)")
    }

    override fun onAttachedToWindow() {
        super.onAttachedToWindow()
        note("attached")
        requestRender(true)
        startCtxPoll()
    }

    override fun onLayout(changed: Boolean, left: Int, top: Int, right: Int, bottom: Int) {
        super.onLayout(changed, left, top, right, bottom)
        if (changed) note("layout")
        requestRender(true)
    }

    override fun onVisibilityChanged(changedView: View, visibility: Int) {
        super.onVisibilityChanged(changedView, visibility)
        note("visibility changed")
        requestRender(true)
    }

    override fun onWindowVisibilityChanged(visibility: Int) {
        super.onWindowVisibilityChanged(visibility)
        note("window visibility $visibility")
        requestRender(true)
    }

    override fun onWindowFocusChanged(hasWindowFocus: Boolean) {
        super.onWindowFocusChanged(hasWindowFocus)
        note("window focus $hasWindowFocus")
        requestRender(true)
    }

    override fun onWindowSystemUiVisibilityChanged(visible: Int) {
        super.onWindowSystemUiVisibilityChanged(visible)
        note("system ui visibility $visible")
        requestRender(true)
    }

    /** Called by the activity for events the view cannot see itself (the surface below, memory trims). */
    fun redraw(why: String) {
        note(why)
        post { requestRender(true) }
    }

    override fun onSizeChanged(w: Int, h: Int, oldw: Int, oldh: Int) {
        super.onSizeChanged(w, h, oldw, oldh)
        layoutControls(w.toFloat(), h.toFloat())
        holder.setFixedSize((w / 2).coerceAtLeast(1), (h / 2).coerceAtLeast(1))
        note("size changed from ${oldw}x$oldh")
        requestRender(true)
    }

    private fun layoutControls(w: Float, h: Float) {
        if (w <= 0f || h <= 0f) return
        val unit = minOf(w / 16f, h / 9f)
        val margin = unit * 0.55f
        val hitPad = unit * 0.18f

        fun setControl(id: String, cx: Float, cy: Float, bw: Float, bh: Float, pad: Float = hitPad) {
            val c = controls.first { it.id == id }
            c.rect.set(cx - bw / 2f, cy - bh / 2f, cx + bw / 2f, cy + bh / 2f)
            c.hitRect.set(c.rect.left - pad, c.rect.top - pad, c.rect.right + pad, c.rect.bottom + pad)
        }

        // Top-center visibility toggle + settings gear
        val topY = margin + unit * 0.35f
        val topH = unit * 0.65f
        if (padEnabled) {
            setControl("TOGGLE", w / 2f - unit * (if (style != TouchStyle.PAD) 0.75f else 0.45f), topY, unit * (if (style != TouchStyle.PAD) 1.95f else 1.35f), topH, unit * 0.12f)
            setControl("SETTINGS", w / 2f + unit * 0.66f, topY, unit * 0.72f, topH, unit * 0.12f)
            setControl("GSTART", w / 2f + unit * 2.0f, topY, unit * 1.45f, topH, unit * 0.12f)
        } else {
            setControl("GSTART", -1000f, -1000f, 0f, 0f, 0f)
            setControl("TOGGLE", -1000f, -1000f, 0f, 0f, 0f)
            setControl("SETTINGS", w / 2f, topY, unit * 0.78f, topH, unit * 0.14f)
        }

        // Shoulders + Select/Start
        val shW = unit * 2.1f
        val shH = unit * 0.85f
        setControl("L", margin + shW / 2f, margin + shH / 2f, shW, shH)
        setControl("R", w - margin - shW / 2f, margin + shH / 2f, shW, shH)

        val sysW = unit * 1.45f
        val sysH = unit * 0.58f
        setControl("SELECT", margin + shW + unit * 0.35f + sysW / 2f, margin + shH / 2f, sysW, sysH)
        setControl("START", w - margin - shW - unit * 0.35f - sysW / 2f, margin + shH / 2f, sysW, sysH)

        // Left D-pad
        val dCx = margin + unit * 2.0f
        val dCy = h - margin - unit * 2.2f
        val dStep = unit * 1.25f
        val dSize = unit * 1.15f
        setControl("UP", dCx, dCy - dStep, dSize, dSize)
        setControl("DOWN", dCx, dCy + dStep, dSize, dSize)
        setControl("LEFT", dCx - dStep, dCy, dSize, dSize)
        setControl("RIGHT", dCx + dStep, dCy, dSize, dSize)

        // Horizontal analog buttons for DJMAX analog notes
        val aSize = unit * 1.05f
        val aY = h - margin - aSize / 2f
        setControl("AX", dCx + unit * 2.9f, aY, unit * 2.5f, aSize)

        // Right face buttons (PlayStation diamond)
        val fCx = w - margin - unit * 2.1f
        val fCy = h - margin - unit * 2.15f
        val fStep = unit * 1.32f
        val fSize = unit * 1.32f
        setControl("TRI", fCx, fCy - fStep, fSize, fSize)
        setControl("CRO", fCx, fCy + fStep, fSize, fSize)
        setControl("SQU", fCx - fStep, fCy, fSize, fSize)
        setControl("CIR", fCx + fStep, fCy, fSize, fSize)
    }

    private fun isControlVisible(c: Control): Boolean {
        if (!padEnabled) return c.action == Action.OPEN_SETTINGS
        if (!padLive()) return c.action == Action.TOGGLE_VISIBILITY || c.action == Action.OPEN_SETTINGS || c.id == "GSTART"
        return c.id != "GSTART"
    }

    private fun drawControls(canvas: Canvas) {
        val pressedIds = activePointers.values.toSet()
        val unit = minOf(width / 16f, height / 9f).coerceAtLeast(1f)
        strokePaint.strokeWidth = (unit * 0.045f).coerceAtLeast(2f)

        for (c in controls) {
            if (!isControlVisible(c)) continue
            val pressed = c.id in pressedIds
            val isTopBar = c.action == Action.TOGGLE_VISIBILITY || c.action == Action.OPEN_SETTINGS
            val baseAlpha = when {
                isTopBar && pressed -> 150
                isTopBar && (!padEnabled || !padLive()) -> 55
                isTopBar -> 90
                pressed -> 135
                else -> 42
            }
            fillPaint.color = Color.argb(
                baseAlpha,
                Color.red(c.accentColor),
                Color.green(c.accentColor),
                Color.blue(c.accentColor)
            )
            strokePaint.color = Color.argb(
                if (pressed) 220 else if (isTopBar && (!padEnabled || !padLive())) 95 else 140,
                Color.red(c.accentColor),
                Color.green(c.accentColor),
                Color.blue(c.accentColor)
            )
            val corner = minOf(c.rect.width(), c.rect.height()) * 0.24f
            if (c.isRound) {
                val r = minOf(c.rect.width(), c.rect.height()) / 2f
                canvas.drawCircle(c.rect.centerX(), c.rect.centerY(), r, fillPaint)
                canvas.drawCircle(c.rect.centerX(), c.rect.centerY(), r, strokePaint)
            } else {
                canvas.drawRoundRect(c.rect, corner, corner, fillPaint)
                canvas.drawRoundRect(c.rect, corner, corner, strokePaint)
            }

            if (c.action == Action.ANALOG_SLIDER) {
                drawSlider(canvas, c, pressed, unit)
            } else if (c.action == Action.OPEN_SETTINGS) {
                drawGearIcon(canvas, c.rect.centerX(), c.rect.centerY(), minOf(c.rect.width(), c.rect.height()) * 0.28f, pressed)
            } else {
                textPaint.color = Color.argb(if (pressed) 255 else 200, 255, 255, 255)
                textPaint.textSize = minOf(c.rect.height() * 0.44f, unit * 0.48f)
                val label = if (c.action != Action.TOGGLE_VISIBILITY) c.label else when (style) { TouchStyle.GESTURES -> Txt.s(R.string.ov_gestures); TouchStyle.MIXED -> Txt.s(R.string.ov_mixed); else -> c.label }
                val baseline = c.rect.centerY() - (textPaint.descent() + textPaint.ascent()) / 2f
                canvas.drawText(label, c.rect.centerX(), baseline, textPaint)
            }
        }
        if (padEnabled && style != TouchStyle.PAD) {
            if (TouchTable.playing(ctx)) drawKeyboard(canvas, unit) else if (gestures) drawBack(canvas)
        }
    }

    private fun drawSlider(canvas: Canvas, c: Control, pressed: Boolean, unit: Float) {
        val r = c.rect.height() * 0.42f
        val travel = c.rect.width() / 2f - c.rect.height() / 2f
        textPaint.color = Color.argb(if (pressed) 230 else 170, 255, 255, 255)
        textPaint.textSize = minOf(c.rect.height() * 0.36f, unit * 0.4f)
        val baseline = c.rect.centerY() - (textPaint.descent() + textPaint.ascent()) / 2f
        canvas.drawText("◄", c.rect.left + c.rect.height() * 0.32f, baseline, textPaint)
        canvas.drawText("►", c.rect.right - c.rect.height() * 0.32f, baseline, textPaint)
        val kx = c.rect.centerX() + sliderPos * travel
        fillPaint.color = Color.argb(if (pressed) 200 else 120, Color.red(c.accentColor), Color.green(c.accentColor),
                                     Color.blue(c.accentColor))
        canvas.drawCircle(kx, c.rect.centerY(), r, fillPaint)
        canvas.drawCircle(kx, c.rect.centerY(), r, strokePaint)
    }

    private fun sliderValue(c: Control, x: Float): Float {
        val travel = (c.rect.width() / 2f - c.rect.height() / 2f).coerceAtLeast(1f)
        return ((x - c.rect.centerX()) / travel).coerceIn(-1f, 1f)
    }

    private fun drawGearIcon(canvas: Canvas, cx: Float, cy: Float, radius: Float, pressed: Boolean) {
        val alpha = if (pressed) 255 else if (!padEnabled || !padLive()) 170 else 210
        gearPaint.color = Color.argb(alpha, 255, 255, 255)
        gearPaint.strokeWidth = (radius * 0.28f).coerceAtLeast(2f)
        gearPaint.strokeCap = Paint.Cap.ROUND
        canvas.drawCircle(cx, cy, radius * 0.56f, gearPaint)
        val inner = radius * 0.68f
        val outer = radius * 1.05f
        for (i in 0 until 8) {
            val angle = i * (Math.PI / 4.0)
            val cosA = cos(angle).toFloat()
            val sinA = sin(angle).toFloat()
            canvas.drawLine(cx + inner * cosA, cy + inner * sinA, cx + outer * cosA, cy + outer * sinA, gearPaint)
        }
    }

    private fun hitTest(x: Float, y: Float): Control? {
        var best: Control? = null
        var bestDist = Float.MAX_VALUE
        for (c in controls) {
            if (!isControlVisible(c)) continue
            if (c.hitRect.contains(x, y)) {
                val dx = x - c.rect.centerX()
                val dy = y - c.rect.centerY()
                val d = dx * dx + dy * dy
                if (d < bestDist) {
                    bestDist = d
                    best = c
                }
            }
        }
        return best
    }

    override fun onTouchEvent(event: MotionEvent): Boolean {
        val action = event.actionMasked
        if (!padEnabled && action == MotionEvent.ACTION_DOWN) {
            val hit = hitTest(event.getX(0), event.getY(0))
            if (hit == null) return false
        }

        when (action) {
            MotionEvent.ACTION_DOWN, MotionEvent.ACTION_POINTER_DOWN -> {
                val idx = event.actionIndex
                val pid = event.getPointerId(idx)
                val hit = hitTest(event.getX(idx), event.getY(idx))
                if (hit != null) {
                    if (hit.action == Action.TOGGLE_VISIBILITY) {
                        cycleStyle()
                        return true
                    }
                    if (hit.action == Action.ANALOG_SLIDER) {
                        sliderPointer = pid
                        sliderPos = sliderValue(hit, event.getX(idx))
                    }
                    activePointers[pid] = hit.id
                } else if (padEnabled && !padLive()) {
                    gestureDown(pid, event.getX(idx), event.getY(idx))
                }
            }
            MotionEvent.ACTION_MOVE -> {
                for (i in 0 until event.pointerCount) {
                    val pid = event.getPointerId(i)
                    val cur = activePointers[pid]
                    val gg = gst[pid]
                    if (gg != null) { gestureMove(gg, event.getX(i), event.getY(i)); continue }
                    if (pid == sliderPointer) {
                        sliderPos = sliderValue(controls.first { it.id == "AX" }, event.getX(i))
                        continue
                    }
                    if (cur == "TOGGLE") continue
                    val hit = hitTest(event.getX(i), event.getY(i))
                    if (cur == "SETTINGS" || cur == "GSTART") {
                        if (hit?.id != cur) activePointers.remove(pid)
                    } else if (padEnabled && padLive()) {
                        if (hit != null && hit.action != Action.TOGGLE_VISIBILITY && hit.action != Action.OPEN_SETTINGS &&
                            hit.action != Action.ANALOG_SLIDER) {
                            activePointers[pid] = hit.id
                        } else {
                            activePointers.remove(pid)
                        }
                    }
                }
            }
            MotionEvent.ACTION_UP, MotionEvent.ACTION_POINTER_UP -> {
                val idx = event.actionIndex
                val pid = event.getPointerId(idx)
                val prevId = activePointers.remove(pid)
                gst.remove(pid)?.let { gestureUp(it, event.getX(idx), event.getY(idx)) }
                if (pid == sliderPointer) {
                    sliderPointer = -1
                    sliderPos = 0f
                }
                if (prevId == "SETTINGS") {
                    val hit = hitTest(event.getX(idx), event.getY(idx))
                    if (hit?.id == "SETTINGS") {
                        emitState()
                        requestRender()
                        onSettingsClicked?.invoke()
                        return true
                    }
                }
            }
            MotionEvent.ACTION_CANCEL -> {
                gst.clear()
                activePointers.clear()
                sliderPointer = -1
                sliderPos = 0f
            }
        }

        emitState()
        requestRender()
        return true
    }

    fun resetState() {
        gst.clear()
        pulses.clear()
        activePointers.clear()
        sliderPointer = -1
        sliderPos = 0f
        emitState()
        requestRender()
    }

    private fun emitState() {
        var buttons = 0
        var lx = 128
        if (padEnabled) {
            val activeIds = activePointers.values.toSet()
            for (c in controls) {
                if (c.id !in activeIds) continue
                when (c.action) {
                    Action.BUTTON -> buttons = buttons or c.bit
                    Action.ANALOG_SLIDER -> {
                        // A small dead zone in the middle; past it the stick follows the finger.
                        val v = sliderPos
                        lx = if (kotlin.math.abs(v) < 0.15f) 128 else (128f + v * 127.5f).toInt().coerceIn(0, 255)
                    }
                    Action.TOGGLE_VISIBILITY, Action.OPEN_SETTINGS -> {}
                }
            }
        }
        if (padEnabled && style != TouchStyle.PAD) {
            val now = SystemClock.uptimeMillis()
            pulses.entries.removeAll { it.value <= now }
            for (b in pulses.keys) buttons = buttons or b
            for (g in gst.values) if (g.kind == G_KEY) buttons = buttons or g.keys
            if (analogPos != 0f) lx = (128f + analogPos * 127.5f).toInt().coerceIn(0, 255)
            removeCallbacks(releaseTask)
            if (pulses.isNotEmpty()) postDelayed(releaseTask, pulses.values.min() - now + 1)
        }
        val ly = 128
        val triggers = 0
        if (buttons != lastButtons || lx != lastLx || ly != lastLy || triggers != lastTriggers) {
            lastButtons = buttons
            lastLx = lx
            lastLy = ly
            lastTriggers = triggers
            onStateChanged?.invoke(buttons, lx, ly, triggers)
        }
    }

    // ---- Gestures mode (round 62) ----

    var contextProvider: (() -> Int)? = null
    var onHostDialogTap: ((x: Float, y: Float) -> Unit)? = null

    private var ctx = 0
    private var lastCtxLogged = Int.MIN_VALUE
    private val density = resources.displayMetrics.density
    private fun dp(v: Float) = v * density

    // Limits (dp, ms). A finger rests a little while it taps, and a swipe must be far enough that a tap with a
    // slight slide is never read as one.
    private val swipeMinPx get() = dp(40f)       // ~6 mm: more than a tap's slide, less than a comfortable flick
    private val tapSlopPx get() = dp(16f)        // a tap that moves less than this is still a tap
    private val tapMaxMs = 350L                  // longer than this is a hold, not a tap
    private val pressMs = 67L                    // 4 game frames at 59.94 Hz (>= 50 ms): the game sees both edges
    private val analogDragPx get() = dp(24f)     // horizontal slide that turns a left-strip finger into the stick (.2T)
    private val analogRangePx get() = dp(90f)    // slide for full stick deflection
    private val ctxPollMs = 50L

    private val G_MENU = 0
    private val G_KEY = 1
    private val G_ANALOG = 2
    private val G_NONE = 3

    private class G(val x0: Float, val y0: Float, val t0: Long, var kind: Int) {
        var fired = false
        var keys = 0
    }

    private val gst = HashMap<Int, G>()
    private val pulses = HashMap<Int, Long>()    // button bit -> uptime when a one-shot press ends
    private var analogPos = 0f
    private val releaseTask = Runnable { emitState(); requestRender() }
    private val debuggable = (context.applicationInfo.flags and android.content.pm.ApplicationInfo.FLAG_DEBUGGABLE) != 0

    private fun cycleStyle() {
        style = when (style) { TouchStyle.PAD -> TouchStyle.MIXED; TouchStyle.MIXED -> TouchStyle.GESTURES; else -> TouchStyle.PAD }
        TouchStyle.write(context, style)
        resetState()
        layoutControls(width.toFloat(), height.toFloat())
        startCtxPoll()
        note("style $style")
        requestRender(true)
    }

    private val ctxTask = object : Runnable {
        override fun run() {
            if (style == TouchStyle.PAD || !padEnabled || !isAttachedToWindow) return
            val c = contextProvider?.invoke() ?: -1
            if (c >= 0 && c != ctx) {
                val flow = TouchTable.playing(ctx) != TouchTable.playing(c) || TouchTable.paused(ctx) != TouchTable.paused(c)
                ctx = c
                Log.i("EmotionalSense", "overlay: ctx scene=${TouchTable.scene(c)} style=${TouchTable.style(c)} " +
                    "playing=${TouchTable.playing(c)} paused=${TouchTable.paused(c)} cross=${TouchTable.cross(c)} dialog=${TouchTable.hostDialog(c)}")
                if (flow) { gst.clear(); pulses.clear(); activePointers.clear(); sliderPointer = -1; sliderPos = 0f; analogPos = 0f; emitState() }
                requestRender(true)
            }
            postDelayed(this, ctxPollMs)
        }
    }

    private fun startCtxPoll() {
        removeCallbacks(ctxTask)
        if (style != TouchStyle.PAD && padEnabled && isAttachedToWindow) post(ctxTask)
    }

    private fun confirmBit() = if (TouchTable.cross(ctx)) PSP_CTRL_CROSS else PSP_CTRL_CIRCLE
    private fun backBit() = if (TouchTable.cross(ctx)) PSP_CTRL_CIRCLE else PSP_CTRL_CROSS

    private fun pulse(bit: Int) {
        pulses[bit] = SystemClock.uptimeMillis() + pressMs
        emitState()
        requestRender()
    }

    // The 480x272 picture, fitted in the view (the presenter keeps the aspect), and its scale.
    private fun gameRect(): RectF {
        val s = minOf(width / TouchTable.PSP_W, height / TouchTable.PSP_H)
        val gw = TouchTable.PSP_W * s
        val gh = TouchTable.PSP_H * s
        return RectF((width - gw) / 2f, (height - gh) / 2f, (width + gw) / 2f, (height + gh) / 2f)
    }

    // The back arrow: bottom left on the title and the screens without a place of their own, top left on the list and the pause.
    private fun backRect(): RectF {
        val g = gameRect()
        val size = dp(56f)
        val m = dp(12f)
        val top = TouchTable.scene(ctx) == TouchTable.SCENE_LIST || TouchTable.paused(ctx)
        return if (top) RectF(g.left + m, g.top + m, g.left + m + size, g.top + m + size)
        else RectF(g.left + m, g.bottom - m - size, g.left + m + size, g.bottom - m)
    }

    private fun drawBack(canvas: Canvas) {
        val r = backRect()
        fillPaint.color = Color.argb(60, 255, 255, 255)
        strokePaint.color = Color.argb(150, 255, 255, 255)
        strokePaint.strokeWidth = dp(2.5f)
        canvas.drawCircle(r.centerX(), r.centerY(), r.width() / 2f, fillPaint)
        canvas.drawCircle(r.centerX(), r.centerY(), r.width() / 2f, strokePaint)
        val k = r.width() * 0.22f
        val path = Path().apply {
            moveTo(r.centerX() + k * 0.8f, r.centerY() - k)
            lineTo(r.centerX() - k * 0.6f, r.centerY())
            lineTo(r.centerX() + k * 0.8f, r.centerY() + k)
        }
        strokePaint.strokeCap = Paint.Cap.ROUND
        strokePaint.strokeJoin = Paint.Join.ROUND
        canvas.drawPath(path, strokePaint)
    }

    private fun gestureDown(pid: Int, x: Float, y: Float) {
        val now = SystemClock.uptimeMillis()
        if (!TouchTable.playing(ctx)) {
            gst[pid] = G(x, y, now, G_MENU)
            return
        }
        val g = G(x, y, now, G_KEY)
        g.keys = keySetAt(x, y)
        // .2T: the whole left strip can start a stick slide, keys or not
        if (g.keys == 0 && !(TouchTable.twoT(TouchTable.style(ctx)) && x <= strip(false).right)) g.kind = G_NONE
        gst[pid] = g
    }

    private fun gestureMove(g: G, x: Float, y: Float) {
        when (g.kind) {
            G_MENU -> {
                val dx = x - g.x0
                val dy = y - g.y0
                if (!g.fired && hypot(dx, dy) >= swipeMinPx) {
                    g.fired = true
                    pulse(if (abs(dx) >= abs(dy)) (if (dx < 0) PSP_CTRL_LEFT else PSP_CTRL_RIGHT)
                          else (if (dy < 0) PSP_CTRL_UP else PSP_CTRL_DOWN))
                }
            }
            G_KEY -> {
                // .2T: a slide along the left strip is the stick (one finger at a time); otherwise the finger is a key
                // and the keys follow it, like a physical one under a sliding finger.
                if (TouchTable.twoT(TouchTable.style(ctx)) && g.x0 <= strip(false).right && abs(x - g.x0) > analogDragPx &&
                    gst.values.none { it.kind == G_ANALOG }) {
                    g.kind = G_ANALOG
                    g.keys = 0
                } else {
                    g.keys = keySetAt(x, y)
                }
            }
            G_ANALOG -> analogPos = ((x - g.x0) / analogRangePx).coerceIn(-1f, 1f)
        }
        if (g.kind == G_ANALOG) analogPos = ((x - g.x0) / analogRangePx).coerceIn(-1f, 1f)
        emitState()
        requestRender()
    }

    private fun gestureUp(g: G, x: Float, y: Float) {
        if (g.kind == G_ANALOG) analogPos = 0f
        if (g.kind == G_MENU && !g.fired && SystemClock.uptimeMillis() - g.t0 <= tapMaxMs &&
            hypot(x - g.x0, y - g.y0) <= tapSlopPx) tap(x, y)
        emitState()
        requestRender()
    }

    private fun tap(x: Float, y: Float) {
        if (backRect().contains(x, y)) { pulse(backBit()); return }
        val g = gameRect()
        val s = g.width() / TouchTable.PSP_W
        fun hit(a: TouchTable.Area) = a.toView(g, s).contains(x, y)
        if (TouchTable.hostDialog(ctx) != 0) {   // the host draws these: it picks the row, tab or answer at the frame point
            onHostDialogTap?.invoke((x - g.left) / s, (y - g.top) / s)
        } else if (TouchTable.paused(ctx)) {
            pulse(when {
                hit(TouchTable.PAUSE_L1) -> PSP_CTRL_LTRIGGER
                hit(TouchTable.PAUSE_R1) -> PSP_CTRL_RTRIGGER
                else -> confirmBit()
            })
        } else if (TouchTable.scene(ctx) == TouchTable.SCENE_LIST) {
            when {
                hit(TouchTable.LIST_ARROW_L) -> pulse(PSP_CTRL_LEFT)
                hit(TouchTable.LIST_ARROW_R) -> pulse(PSP_CTRL_RIGHT)
                hit(TouchTable.LIST_L1) -> pulse(PSP_CTRL_LTRIGGER)
                hit(TouchTable.LIST_R1) -> pulse(PSP_CTRL_RTRIGGER)
                hit(TouchTable.LIST_SELECT) -> pulse(PSP_CTRL_SELECT)
                hit(TouchTable.LIST_DISC) -> pulse(confirmBit())
            }
        } else if (TouchTable.scene(ctx) == TouchTable.SCENE_TITLE && hit(TouchTable.TITLE_OPTIONS)) {
            pulse(PSP_CTRL_SELECT)
        } else {
            pulse(confirmBit())
        }
    }

    // ---- the touch keyboard ----

    private fun styleKeys() = TouchTable.STYLE_KEYS[TouchTable.style(ctx)] ?: TouchTable.STYLE_KEYS.getValue(0)

    /** The strip beside the lanes: left (false) or right (true), as view coordinates; the keys sit in its lower part. */
    private fun strip(right: Boolean): RectF {
        val g = gameRect()
        val s = g.width() / TouchTable.PSP_W
        val top = minOf(width / 16f, height / 9f) * 1.5f   // below the top bar
        return if (right) RectF(g.left + TouchTable.LANE_R * s, top, width.toFloat(), height.toFloat())
        else RectF(0f, top, g.left + TouchTable.LANE_L * s, height.toFloat())
    }

    // Three slots as a triangle: two low keys side by side, one high key centred above them, KEY_GAP_DP apart,
    // the cluster centred in the strip.
    private fun keyRect(k: TouchTable.Key): RectF {
        val r = strip(k.right)
        val kw = TouchTable.KEY_W * r.width()
        val kh = TouchTable.KEY_H * r.height()
        val g = dp(TouchTable.KEY_GAP_DP)
        val cx = r.centerX() + (k.slot - 1) * (kw + g) / 2f
        val mid = r.top + 0.56f * r.height()
        val cy = if (k.slot == 1) mid - (kh + g) / 2f else mid + (kh + g) / 2f
        return RectF(cx - kw / 2f, cy - kh / 2f, cx + kw / 2f, cy + kh / 2f)
    }

    private fun rectDist(r: RectF, x: Float, y: Float): Float =
        hypot(maxOf(r.left - x, 0f, x - r.right), maxOf(r.top - y, 0f, y - r.bottom))

    private fun rectGap(a: RectF, b: RectF): Float =
        hypot(maxOf(a.left - b.right, 0f, b.left - a.right), maxOf(a.top - b.bottom, 0f, b.top - a.bottom))

    /**
     * Buttons pressed by a finger at (x, y), by the geometry of the keys alone: on a key, that key; in the gap between
     * two neighbouring keys (the point lies between them: its distances to the two rectangles add up to the gap), both;
     * where three gaps meet, three; anywhere else nothing. Nothing between the strips (the lanes).
     */
    private fun keySetAt(x: Float, y: Float, keys: List<TouchTable.Key> = styleKeys()): Int {
        val right = when {
            x <= strip(false).right -> false
            x >= strip(true).left -> true
            else -> return 0
        }
        val side = keys.filter { it.right == right }
        val rects = side.map { keyRect(it) }
        for (i in side.indices) if (rects[i].contains(x, y)) return side[i].bit
        var bits = 0
        for (i in side.indices) for (j in i + 1 until side.size) {
            val g = rectGap(rects[i], rects[j])
            if (g <= 0f) continue   // overlapping in both axes cannot happen with these slots
            if (rectDist(rects[i], x, y) + rectDist(rects[j], x, y) <= g * 1.1f + TouchTable.GAP_SLACK_PX) bits = bits or side[i].bit or side[j].bit
        }
        return bits
    }

    private var regionBmp: Bitmap? = null
    private var regionKey = ""

    private fun drawKeyboard(canvas: Canvas, unit: Float) {
        val keys = styleKeys()
        val twoT = TouchTable.twoT(TouchTable.style(ctx))
        if (debuggable) drawRegions(canvas, keys)
        val pressed = lastButtons.coerceAtLeast(0)
        if (twoT) {   // the stick area: the left strip, yellow, with the finger's offset
            val r = strip(false)
            fillPaint.color = Color.argb(if (analogPos != 0f) 46 else 24, 255, 214, 64)
            canvas.drawRoundRect(r, dp(16f), dp(16f), fillPaint)
            strokePaint.color = Color.argb(110, 255, 214, 64)
            strokePaint.strokeWidth = dp(2f)
            canvas.drawRoundRect(r, dp(16f), dp(16f), strokePaint)
            textPaint.color = Color.argb(140, 255, 214, 64)
            textPaint.textSize = unit * 0.5f
            canvas.drawText("\u25C4  \u25BA", r.centerX(), r.top + unit * 0.7f + unit * 0.2f, textPaint)
            if (analogPos != 0f) {
                val kx = r.centerX() + analogPos * r.width() * 0.35f
                fillPaint.color = Color.argb(150, 255, 214, 64)
                canvas.drawCircle(kx, r.top + unit * 0.9f + dp(20f), dp(14f), fillPaint)
            }
        }
        for (k in keys) {
            val key = keyRect(k)
            val on = pressed and k.bit != 0
            val base = if (k.gray) Color.rgb(200, 200, 205) else Color.rgb(90, 160, 255)
            fillPaint.color = Color.argb(if (on) 130 else 40, Color.red(base), Color.green(base), Color.blue(base))
            strokePaint.color = Color.argb(if (on) 230 else 120, Color.red(base), Color.green(base), Color.blue(base))
            strokePaint.strokeWidth = (unit * 0.045f).coerceAtLeast(2f)
            // A tall rectangle, colour only: grey at the tips, blue in the middle. No symbol.
            canvas.drawRoundRect(key, dp(14f), dp(14f), fillPaint)
            canvas.drawRoundRect(key, dp(14f), dp(14f), strokePaint)
        }
    }

    // Debug builds only: where each region starts. Single-key regions are faint, the between bands are bright.
    private fun drawRegions(canvas: Canvas, keys: List<TouchTable.Key>) {
        val step = 6
        val key = "$width x $height ${TouchTable.style(ctx)}"
        if (regionBmp == null || regionKey != key) {
            val bw = width / step
            val bh = height / step
            val bmp = Bitmap.createBitmap(bw.coerceAtLeast(1), bh.coerceAtLeast(1), Bitmap.Config.ARGB_8888)
            for (yy in 0 until bh) for (xx in 0 until bw) {
                val bits = keySetAt(xx * step + step / 2f, yy * step + step / 2f, keys)
                val n = Integer.bitCount(bits)
                bmp.setPixel(xx, yy, when (n) {
                    0 -> 0
                    1 -> Color.argb(22, 120 + (bits % 7) * 15, 120, 200)
                    2 -> Color.argb(110, 255, 160, 0)
                    else -> Color.argb(130, 255, 40, 160)
                })
            }
            regionBmp = bmp
            regionKey = key
            logBands(keys)
        }
        canvas.save()
        canvas.scale(step.toFloat(), step.toFloat())
        canvas.drawBitmap(regionBmp!!, 0f, 0f, null)
        canvas.restore()
    }

    // Debug builds: the sizes (dp) of the keys and of the gaps that press two, so the report has numbers.
    private fun logBands(keys: List<TouchTable.Key>) {
        for (right in listOf(false, true)) {
            val side = keys.filter { it.right == right }
            for (i in side.indices) {
                val a = keyRect(side[i])
                Log.i("EmotionalSense", "overlay: key ${side[i]} ${(a.width() / density).toInt()}x${(a.height() / density).toInt()} dp")
                for (j in i + 1 until side.size) {
                    val b = keyRect(side[j])
                    Log.i("EmotionalSense", "overlay: gap ${side[i]}-${side[j]} ${(rectGap(a, b) / density).toInt()} dp")
                }
            }
        }
    }
}
