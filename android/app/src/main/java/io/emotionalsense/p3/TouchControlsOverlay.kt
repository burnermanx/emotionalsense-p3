package io.emotionalsense.p3

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Path
import android.graphics.PixelFormat
import android.graphics.PorterDuff
import android.graphics.RectF
import android.media.AudioAttributes
import android.os.Build
import android.os.SystemClock
import android.os.VibrationAttributes
import android.os.VibrationEffect
import android.os.Vibrator
import android.os.VibratorManager
import android.util.Log
import android.view.HapticFeedbackConstants
import android.view.MotionEvent
import android.view.SurfaceHolder
import android.view.SurfaceView
import kotlin.math.PI
import kotlin.math.atan2
import kotlin.math.cos
import kotlin.math.hypot
import kotlin.math.min
import kotlin.math.sin

/**
 * Adaptive & Classic on-screen touch controller overlay for EmotionalSense-P3 (Android).
 *
 * Keeps the CPU-drawn translucent SurfaceView media overlay from round 38d so the pad never
 * blinks on Adreno 512 / Android 12, while adopting the Metro curved petal design:
 * - Adaptive gameplay:
 *   - Dome-shaped curved arc-sector petals (C3-A style) with 1-thumb chord bridges.
 *   - No L/R FX arcs during gameplay.
 *   - Right fan always shows 3 petals (□ △ ○) in all .2T modes (3.2T, 4.2T, 6.2T).
 *   - Left-hand inner curved turntable rail (◄ ◎ ►) in .2T modes with ultra-sensitive 1D X axis.
 *   - Light glass translucency (~25-30% fill) during gameplay so side tracks remain clearly visible.
 *   - Conditional amber FEVER arc above the right fan when manual Fever is active.
 *   - Auto-fading glyphs after 2.8s hold + 1.0s fade.
 * - Adaptive menus:
 *   - Sculpted D-pad + Confirm/Back + contextual buttons for Song Select, Mission, Lounge,
 *     Pause/Game Over, Host Options, and Result.
 *   - Passes taps outside buttons through to nativeHostDialogTap() when a host dialog is open.
 * - Classic layout:
 *   - Sculpted D-pad + face diamond + L/R/SELECT/START + 1D turntable rail on .2T.
 * - Calibrated haptic ticks on rising-edge button presses and turntable direction changes.
 */
class TouchControlsOverlay(
    context: Context,
    private val touchLayout: String,
    initialHapticsLevel: Int,
    private val initialStyle: Int,
    private val initialConfirmSwap: Boolean,
) : SurfaceView(context), SurfaceHolder.Callback {

    companion object {
        const val MAX_RAISE = 25
        const val MIN_SIDE = -8
        const val MAX_SIDE = 16
        const val B_SELECT = 0x0001
        const val B_START = 0x0008
        const val B_UP = 0x0010
        const val B_RIGHT = 0x0020
        const val B_DOWN = 0x0040
        const val B_LEFT = 0x0080
        const val B_L = 0x0100
        const val B_R = 0x0200
        const val B_TRI = 0x1000
        const val B_CIR = 0x2000
        const val B_CROSS = 0x4000
        const val B_SQ = 0x8000

        private const val ANALOG_CENTER = 128
        private const val HINT_HOLD_MS = 2800L
        private const val HINT_FADE_MS = 1000L
    }

    private enum class NoteTone {
        NONE,
        BLUE_NOTE,
        LEFT_RED_STRIPE,
        RIGHT_BLUE_STRIPE,
        FEVER_ARC,
    }

    private enum class ShapeKind {
        ARC_SECTOR,
        ROUND_RECT,
        CIRCLE,
        BRIDGE,
        TURNTABLE_ARC,
        TURNTABLE_RAIL,
    }

    private enum class GlyphKind {
        NONE,
        ARROW_L,
        ARROW_U,
        ARROW_R,
        ARROW_D,
        FACE_SQ,
        FACE_TRI,
        FACE_CIR,
        FACE_CROSS,
        SHOULDER_L,
        SHOULDER_R,
        FEVER,
        SELECT_MODE,
        START_BTN,
        PAUSE_ICON,
        CONFIRM_SUB,
        BACK_SUB,
        STUDIO_SUB,
        EFFECT_SUB,
        SP_MISSION_SUB,
    }

    private class Control(
        val bit: Int,
        val shape: ShapeKind,
        val glyph: GlyphKind,
        val subGlyph: GlyphKind = GlyphKind.NONE,
        val tier: Int = 0, // 0=primary, 1=secondary, 2=accent
        val noteTone: NoteTone = NoteTone.NONE,
    ) {
        val rect = RectF()
        val path = Path()
        var cx = 0f
        var cy = 0f
        var rIn = 0f
        var rOut = 0f
        var aStart = 0f
        var aSweep = 0f
        var radius = 0f
        var corner = 0f
        var hitPad = 0f

        fun moveX(d: Float) {
            cx += d
            rect.offset(d, 0f)
            path.offset(d, 0f)
        }
    }

    var onStateChanged: ((buttons: Int, lx: Int, ly: Int, triggers: Int) -> Unit)? = null
    var onHostDialogTap: ((x: Float, y: Float) -> Unit)? = null

    // P3 Dark Stage & Neon palette
    private val gpFillDark = Color.argb(74, 20, 26, 36)
    private val gpFillBlue = Color.argb(76, 24, 128, 240)
    private val gpFillFever = Color.argb(68, 245, 158, 11)
    private val gpFillPressed = Color.argb(158, 245, 158, 11)
    private val gpEdgeDark = Color.argb(170, 198, 208, 222)
    private val gpEdgeBlue = Color.argb(195, 112, 214, 255)
    private val gpEdgeFever = Color.argb(205, 255, 206, 86)
    private val gpEdgePressed = Color.argb(240, 255, 224, 130)

    private val menuFillPrimary = Color.argb(148, 16, 21, 28)
    private val menuFillSecondary = Color.argb(156, 24, 32, 44)
    private val menuFillAccent = Color.argb(168, 42, 34, 16)
    private val menuFillPressed = Color.argb(218, 245, 158, 11)
    private val menuEdgeNormal = Color.argb(205, 170, 184, 200)
    private val menuEdgeAccent = Color.argb(240, 245, 178, 36)
    private val menuEdgePressed = Color.argb(255, 255, 232, 160)

    private val bridgeFill = Color.argb(175, 245, 178, 36)
    private val bridgeEdge = Color.argb(225, 255, 240, 185)
    private val leftRedStripe = Color.rgb(255, 58, 98)
    private val rightBlueStripe = Color.rgb(58, 162, 255)
    private val inkWhite = Color.rgb(242, 246, 250)
    private val inkBlue = Color.rgb(242, 250, 255)
    private val inkAmber = Color.rgb(255, 214, 102)
    private val shadowColor = Color.argb(60, 0, 0, 0)

    // Turntable neon colors
    private val ttFillIdle = Color.argb(60, 148, 52, 235)
    private val ttEdgeIdle = Color.argb(200, 224, 92, 255)
    private val ttRailLine = Color.argb(120, 235, 170, 255)
    private val ttTickLine = Color.argb(110, 240, 185, 255)
    private val ttFillLeft = Color.argb(120, 255, 54, 168)
    private val ttEdgeLeft = Color.argb(240, 255, 128, 204)
    private val ttFillRight = Color.argb(120, 40, 214, 255)
    private val ttEdgeRight = Color.argb(240, 140, 236, 255)

    private val density = resources.displayMetrics.density
    private fun dp(v: Float): Float = v * density

    // Haptics (matching Metro)
    private val vibrator: Vibrator? = run {
        if (Build.VERSION.SDK_INT >= 31) {
            (context.getSystemService(Context.VIBRATOR_MANAGER_SERVICE) as? VibratorManager)?.defaultVibrator
        } else {
            @Suppress("DEPRECATION")
            context.getSystemService(Context.VIBRATOR_SERVICE) as? Vibrator
        }
    }
    private val hasAmpControl: Boolean = vibrator?.hasAmplitudeControl() == true
    private val supportsPrimitiveTick: Boolean = if (Build.VERSION.SDK_INT >= 31) {
        vibrator?.areAllPrimitivesSupported(VibrationEffect.Composition.PRIMITIVE_TICK) == true
    } else {
        false
    }
    private val supportsEffectTick: Boolean = if (Build.VERSION.SDK_INT >= 30) {
        vibrator?.areEffectsSupported(VibrationEffect.EFFECT_TICK)?.firstOrNull() ==
            Vibrator.VIBRATION_EFFECT_SUPPORT_YES
    } else {
        false
    }
    private val levelEffects: Array<VibrationEffect?> = arrayOf(
        null,
        buildLevelEffect(1),
        buildLevelEffect(2),
        buildLevelEffect(3),
    )

    private fun buildLevelEffect(level: Int): VibrationEffect? {
        if (Build.VERSION.SDK_INT >= 31 && supportsPrimitiveTick) {
            val scale = when (level) {
                1 -> 0.35f
                3 -> 1.0f
                else -> 0.65f
            }
            return VibrationEffect.startComposition()
                .addPrimitive(VibrationEffect.Composition.PRIMITIVE_TICK, scale)
                .compose()
        }
        if (Build.VERSION.SDK_INT >= 29 && supportsEffectTick && hasAmpControl) {
            return when (level) {
                1 -> VibrationEffect.createPredefined(VibrationEffect.EFFECT_TICK)
                3 -> VibrationEffect.createPredefined(VibrationEffect.EFFECT_CLICK)
                else -> VibrationEffect.createOneShot(14L, 130)
            }
        }
        if (hasAmpControl) {
            val ms = when (level) {
                1 -> 12L
                3 -> 22L
                else -> 16L
            }
            val amp = when (level) {
                1 -> 70
                3 -> 200
                else -> 125
            }
            return VibrationEffect.createOneShot(ms, amp)
        }
        val ms = when (level) {
            1 -> 45L
            3 -> 70L
            else -> 55L
        }
        return VibrationEffect.createOneShot(ms, VibrationEffect.DEFAULT_AMPLITUDE)
    }

    @Suppress("DEPRECATION")
    private val gameAudioAttrs: AudioAttributes = AudioAttributes.Builder()
        .setUsage(AudioAttributes.USAGE_GAME)
        .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
        .build()

    private val gameVibAttrs: VibrationAttributes? = if (Build.VERSION.SDK_INT >= 33) {
        VibrationAttributes.createForUsage(VibrationAttributes.USAGE_MEDIA)
    } else {
        null
    }

    private var lastHapticMs = 0L
    private var hapticsLevel = initialHapticsLevel.coerceIn(0, 3)

    private val controls = ArrayList<Control>(16)
    private var ttControl: Control? = null
    private val tmpRect = RectF()
    private val tmpPath = Path()

    private val shadowPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.FILL }
    private val fillPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.FILL }
    private val strokePaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.STROKE
        strokeJoin = Paint.Join.ROUND
        strokeCap = Paint.Cap.ROUND
    }
    private val glyphStrokePaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.STROKE
        strokeJoin = Paint.Join.ROUND
        strokeCap = Paint.Cap.ROUND
    }
    private val glyphFillPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.FILL }
    private val textPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        textAlign = Paint.Align.CENTER
        isFakeBoldText = true
    }
    private val subTextPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        textAlign = Paint.Align.CENTER
        isFakeBoldText = true
    }

    private var viewW = 0
    private var viewH = 0
    private var sceneKind = TouchTable.SCENE_BOOT_OR_TITLE
    private var calibTest = false
    private var keyMode = TouchTable.MODE_4T
    private var showManualFever = false
    private var btnStyle = initialStyle
    private var confirmSwap = initialConfirmSwap
    private var lastPackedCtx = Int.MIN_VALUE

    private var padEnabled = true
    private var mask = 0
    private var stickLx = ANALOG_CENTER
    private var ttPointerId = -1
    private var ttOriginX = 0f
    private var ttVisualNorm = 0f // -1..1 for sliding vinyl knob
    private var lastButtons = -1
    private var lastLx = -1
    private var gameplayStartMs = 0L

    private var renderQueued = false
    private var renderForced = false
    private var lastRenderedKey = ""
    private var fadeAnimScheduled = false

    private val renderTask = Runnable {
        renderQueued = false
        renderNow()
    }

    private val fadeTick = Runnable {
        fadeAnimScheduled = false
        renderNow(force = true)
    }

    init {
        setZOrderMediaOverlay(true)
        holder.setFormat(PixelFormat.TRANSLUCENT)
        holder.addCallback(this)
        isHapticFeedbackEnabled = true
    }

    /** How far the lower buttons are lifted, in percent of the screen's height (0..MAX_RAISE); the ones at the top stay. */
    var raise = 0
        set(v) {
            field = v.coerceIn(0, MAX_RAISE)
            if (viewW > 0 && viewH > 0) rebuildLayout()
            requestRender(force = true)
        }

    /** Extra distance between the buttons and the two side edges, in percent of the screen's width: below 0 = nearer the edges. */
    var side = 0
        set(v) {
            field = v.coerceIn(MIN_SIDE, MAX_SIDE)
            if (viewW > 0 && viewH > 0) rebuildLayout()
            requestRender(force = true)
        }

    /** Drawn under the buttons: the preview's lane (TouchPositionActivity). */
    var backdrop: ((Canvas) -> Unit)? = null

    fun setHapticsLevel(level: Int) {
        hapticsLevel = level.coerceIn(0, 3)
    }

    fun setPadEnabled(enabled: Boolean) {
        if (padEnabled == enabled) return
        padEnabled = enabled
        if (!enabled) {
            resetState()
        }
        requestRender(force = true)
    }

    fun resetState() {
        mask = 0
        stickLx = ANALOG_CENTER
        ttPointerId = -1
        ttVisualNorm = 0f
        emitState(force = true)
        requestRender(force = true)
    }

    fun redraw(why: String) {
        Log.i("EmotionalSense", "overlay: $why (${viewW}x$viewH, pad $padEnabled, scene $sceneKind, mode $keyMode)")
        post { requestRender(force = true) }
    }

    fun updateContext(raw: Int) {
        if (raw == lastPackedCtx) return
        lastPackedCtx = raw
        val decoded = TouchTable.decodeContext(raw, initialStyle, initialConfirmSwap)
        if (!decoded.valid) return

        // The calibration's test stage is played for real: the gameplay layout, with a cancel button added.
        val test = decoded.sceneKind == TouchTable.SCENE_CALIB_TEST
        val kind = if (test) TouchTable.SCENE_GAMEPLAY_ACTIVE else decoded.sceneKind

        val layoutDirty = kind != sceneKind ||
            test != calibTest ||
            decoded.keyMode != keyMode ||
            decoded.showManualFever != showManualFever ||
            decoded.confirmSwap != confirmSwap

        val enteringGameplay = kind == TouchTable.SCENE_GAMEPLAY_ACTIVE &&
            sceneKind != TouchTable.SCENE_GAMEPLAY_ACTIVE

        sceneKind = kind
        calibTest = test
        keyMode = decoded.keyMode
        showManualFever = decoded.showManualFever
        btnStyle = decoded.btnStyle
        confirmSwap = decoded.confirmSwap

        if (enteringGameplay) {
            gameplayStartMs = SystemClock.uptimeMillis()
        }
        if (layoutDirty && viewW > 0 && viewH > 0) {
            if (sceneKind != TouchTable.SCENE_GAMEPLAY_ACTIVE && ttPointerId != -1) {
                ttPointerId = -1
                stickLx = ANALOG_CENTER
                ttVisualNorm = 0f
                emitState(force = true)
            }
            rebuildLayout()
        }
        requestRender(force = true)
    }

    override fun surfaceCreated(holder: SurfaceHolder) {
        requestRender(force = true)
    }

    override fun surfaceChanged(holder: SurfaceHolder, format: Int, width: Int, height: Int) {
        requestRender(force = true)
    }

    override fun surfaceDestroyed(holder: SurfaceHolder) {
        removeCallbacks(renderTask)
        removeCallbacks(fadeTick)
        renderQueued = false
        fadeAnimScheduled = false
    }

    override fun onSizeChanged(w: Int, h: Int, oldw: Int, oldh: Int) {
        super.onSizeChanged(w, h, oldw, oldh)
        viewW = w
        viewH = h
        if (w > 0 && h > 0) {
            // Crisp buffer capped at 0.75x for very tall displays while staying CPU-fast
            val scale = if (w > 1920 || h > 1080) 0.75f else 1.0f
            holder.setFixedSize((w * scale).toInt().coerceAtLeast(1), (h * scale).toInt().coerceAtLeast(1))
            rebuildLayout()
            requestRender(force = true)
        }
    }

    private fun requestRender(force: Boolean = false) {
        if (force) renderForced = true
        if (renderQueued) return
        renderQueued = true
        post(renderTask)
    }

    private fun renderNow(force: Boolean = false) {
        val h = holder
        if (!h.surface.isValid || viewW <= 0 || viewH <= 0) return
        val hintAlpha = gameplayHintAlpha()
        val key = "$viewW:$viewH:$padEnabled:$sceneKind:$keyMode:$showManualFever:$btnStyle:$confirmSwap:$mask:$stickLx:${(ttVisualNorm * 32).toInt()}:${(hintAlpha * 40).toInt()}"
        if (!force && !renderForced && key == lastRenderedKey) return

        val canvas = try {
            h.lockCanvas()
        } catch (_: Exception) {
            null
        } ?: return
        try {
            canvas.drawColor(Color.TRANSPARENT, PorterDuff.Mode.CLEAR)
            if (padEnabled) {
                val sx = canvas.width.toFloat() / viewW.toFloat()
                val sy = canvas.height.toFloat() / viewH.toFloat()
                canvas.scale(sx, sy)
                backdrop?.invoke(canvas)
                drawControls(canvas, hintAlpha)
            }
            lastRenderedKey = key
            renderForced = false
        } finally {
            h.unlockCanvasAndPost(canvas)
        }

        // Schedule animation frames ONLY while glyphs are actively fading in gameplay
        if (padEnabled && touchLayout != "classic" && sceneKind == TouchTable.SCENE_GAMEPLAY_ACTIVE && hintAlpha > 0f) {
            if (!fadeAnimScheduled) {
                fadeAnimScheduled = true
                postOnAnimation(fadeTick)
            }
        } else if (fadeAnimScheduled) {
            removeCallbacks(fadeTick)
            fadeAnimScheduled = false
        }
    }

    // ---- Layout ----

    private fun rebuildLayout() {
        controls.clear()
        ttControl = null
        val w = viewW.toFloat()
        val u = min(w, viewH.toFloat())
        val h = viewH * (1f - raise / 100f)      // the lower buttons hang from here

        if (sceneKind == TouchTable.SCENE_RESULT) {
            buildResultButton(w, viewH.toFloat(), u)
            return
        }
        // A measuring stage: one big tap button on the left, finish early and cancel on the right.
        if (sceneKind == TouchTable.SCENE_CALIB_TAP || sceneKind == TouchTable.SCENE_CALIB_WAIT) {
            addRoundRect(B_SELECT, w - u * 0.300f, u * 0.085f, u * 0.170f, u * 0.090f, u * 0.026f, GlyphKind.SELECT_MODE)
            addRoundRect(B_START, w - u * 0.110f, u * 0.085f, u * 0.170f, u * 0.090f, u * 0.026f, GlyphKind.START_BTN)
            addCircle(B_CROSS, u * 0.270f, h - u * 0.300f, u * 0.220f, GlyphKind.FACE_CROSS)
            return
        }
        if (sceneKind == TouchTable.SCENE_CALIB_DIALOG) return

        if (touchLayout == "classic") {
            buildClassicLayout(w, h, u)      // has START and SELECT already
            placeSides(w)
            return
        }

        if (sceneKind == TouchTable.SCENE_GAMEPLAY_ACTIVE) {
            buildAdaptiveGameplay(w, h, u)
            placeSides(w)
            if (calibTest) addRoundRect(B_SELECT, w - u * 0.240f, u * 0.078f, u * 0.170f, u * 0.090f, u * 0.022f, GlyphKind.SELECT_MODE)
        } else {
            buildAdaptiveMenu(w, h, u)
            placeSides(w)
        }
    }

    /** Moves the left and right groups, mirrored, so that both are at the same distance from their edge; neither crosses the middle. */
    private fun placeSides(w: Float) {
        val sides = controls.filter { it.glyph != GlyphKind.PAUSE_ICON && kotlin.math.abs(it.cx - w / 2f) > w * 0.1f }
        val (left, right) = sides.partition { it.cx < w / 2f }
        if (left.isEmpty() || right.isEmpty()) return
        val gapL = left.minOf { it.rect.left }
        val gapR = w - right.maxOf { it.rect.right }
        val room = min(w / 2f - left.maxOf { it.rect.right } + gapL, right.minOf { it.rect.left } - w / 2f + gapR)
        val base = min(gapL, gapR)
        val gap = min(base + w * side / 100f, room).coerceAtLeast(min(base, 0f))
        left.forEach { it.moveX(gap - gapL) }
        right.forEach { it.moveX(gapR - gap) }
    }

    private fun buildAdaptiveGameplay(w: Float, h: Float, u: Float) {
        // Discreet pause icon in top-right bezel
        addRoundRect(B_START, w - u * 0.072f, u * 0.078f, u * 0.090f, u * 0.090f, u * 0.022f, GlyphKind.PAUSE_ICON)

        val hasTt = TouchTable.isTwoT(keyMode)
        val leftCount = when (keyMode) {
            TouchTable.MODE_4T, TouchTable.MODE_42T -> 2
            else -> 3
        }
        // User spec: right side ALWAYS shows 3 petals (□ △ ○) in all .2T modes (3.2T, 4.2T, 6.2T)
        val rightCount = if (keyMode == TouchTable.MODE_4T) 2 else 3

        val cy = if (hasTt) h * 1.015f else h * 1.055f
        val rIn = u * 0.220f
        val rOut = u * 0.450f

        // Left fan (dome arch ∩ pivoting from bottom-left: ◄ lower, ▲ apex, ► higher)
        val lcx = w * (if (leftCount == 3) 0.195f else 0.205f)
        if (leftCount == 2) {
            addArcPetal(B_LEFT, lcx, cy, rIn, rOut, -150f, 40f, GlyphKind.ARROW_L, noteTone = NoteTone.LEFT_RED_STRIPE)
            addArcPetal(B_UP, lcx, cy, rIn, rOut, -106f, 40f, GlyphKind.ARROW_U, tier = 1, noteTone = NoteTone.BLUE_NOTE)
            addPolarBridge(B_LEFT or B_UP, lcx, cy, (rIn + rOut) * 0.5f, -108f, u * 0.036f)
        } else {
            addArcPetal(B_LEFT, lcx, cy, rIn, rOut, -146f, 32f, GlyphKind.ARROW_L, noteTone = NoteTone.LEFT_RED_STRIPE)
            addArcPetal(B_UP, lcx, cy, rIn, rOut, -111f, 32f, GlyphKind.ARROW_U, tier = 1, noteTone = NoteTone.BLUE_NOTE)
            addArcPetal(B_RIGHT, lcx, cy, rIn, rOut, -76f, 32f, GlyphKind.ARROW_R, noteTone = NoteTone.LEFT_RED_STRIPE)
            addPolarBridge(B_LEFT or B_UP, lcx, cy, (rIn + rOut) * 0.5f, -112.5f, u * 0.033f)
            addPolarBridge(B_UP or B_RIGHT, lcx, cy, (rIn + rOut) * 0.5f, -77.5f, u * 0.033f)
        }

        // Left-hand curved Turntable rail (Candidate 1 position + Candidate 3 vinyl rail look)
        if (hasTt) {
            val aStart = if (leftCount == 2) -152f else -144f
            val aSweep = if (leftCount == 2) 92f else 98f
            ttControl = addTurntableArc(lcx, cy, u * 0.082f, u * 0.196f, aStart, aSweep)
        }

        // Right fan (mirrored dome arch ∩; ALWAYS 3 petals in 3.2T / 4.2T / 6.2T)
        val rcx = w * (if (rightCount == 3) 0.805f else 0.795f)
        if (rightCount == 2) {
            addArcPetal(B_TRI, rcx, cy, rIn, rOut, -114f, 40f, GlyphKind.FACE_TRI, tier = 1, noteTone = NoteTone.BLUE_NOTE)
            addArcPetal(B_CIR, rcx, cy, rIn, rOut, -70f, 40f, GlyphKind.FACE_CIR, noteTone = NoteTone.RIGHT_BLUE_STRIPE)
            addPolarBridge(B_TRI or B_CIR, rcx, cy, (rIn + rOut) * 0.5f, -72f, u * 0.036f)
        } else {
            addArcPetal(B_SQ, rcx, cy, rIn, rOut, -136f, 32f, GlyphKind.FACE_SQ, noteTone = NoteTone.RIGHT_BLUE_STRIPE)
            addArcPetal(B_TRI, rcx, cy, rIn, rOut, -101f, 32f, GlyphKind.FACE_TRI, tier = 1, noteTone = NoteTone.BLUE_NOTE)
            addArcPetal(B_CIR, rcx, cy, rIn, rOut, -66f, 32f, GlyphKind.FACE_CIR, noteTone = NoteTone.RIGHT_BLUE_STRIPE)
            addPolarBridge(B_SQ or B_TRI, rcx, cy, (rIn + rOut) * 0.5f, -102.5f, u * 0.033f)
            addPolarBridge(B_TRI or B_CIR, rcx, cy, (rIn + rOut) * 0.5f, -67.5f, u * 0.033f)
        }

        // Conditional manual FEVER arc above the right fan
        if (showManualFever) {
            addArcPetal(B_CROSS, rcx, cy, u * 0.482f, u * 0.566f, -106f, 48f, GlyphKind.FEVER, tier = 2, noteTone = NoteTone.FEVER_ARC)
        }
    }

    /* The result screen draws the score bottom right, so its only button goes to the black bar beside the picture, or,
     * where there is no room there, to the empty top right corner of the picture. */
    private fun buildResultButton(w: Float, h: Float, u: Float) {
        val s = min(w / TouchTable.PSP_W, h / TouchTable.PSP_H)
        val barW = (w - TouchTable.PSP_W * s) / 2f
        val barSize = min(u * 0.185f, barW * 0.92f)
        val inBar = barSize >= u * 0.10f
        val size = if (inBar) barSize else u * 0.12f
        val x = if (inBar) w - barW / 2f else barW + 452f * s
        val y = if (inBar) h * 0.705f else (h - TouchTable.PSP_H * s) / 2f + 50f * s
        addRoundRect(
            if (confirmSwap) B_CROSS else B_CIR, x, y, size, size, size * 0.28f,
            if (confirmSwap) GlyphKind.FACE_CROSS else GlyphKind.FACE_CIR, sub = GlyphKind.CONFIRM_SUB, tier = 2,
        )
    }

    private fun buildAdaptiveMenu(w: Float, h: Float, u: Float) {
        val confirmBit = if (confirmSwap) B_CROSS else B_CIR
        val confirmGlyph = if (confirmSwap) GlyphKind.FACE_CROSS else GlyphKind.FACE_CIR

        // Sculpted D-pad (bottom-left)
        val dx = w * 0.175f
        val dy = h * 0.695f
        val step = u * 0.145f
        val armW = u * 0.132f
        val armH = u * 0.128f
        val rad = u * 0.028f
        addRoundRect(B_UP, dx, dy - step, armW, armH, rad, GlyphKind.ARROW_U)
        addRoundRect(B_DOWN, dx, dy + step, armW, armH, rad, GlyphKind.ARROW_D)
        addRoundRect(B_LEFT, dx - step, dy, armH, armW, rad, GlyphKind.ARROW_L)
        addRoundRect(B_RIGHT, dx + step, dy, armH, armW, rad, GlyphKind.ARROW_R)

        // Confirm (primary) + Back (secondary) on bottom-right
        val cancelBit = if (confirmSwap) B_CIR else B_CROSS
        val cancelGlyph = if (confirmSwap) GlyphKind.FACE_CIR else GlyphKind.FACE_CROSS
        addRoundRect(
            confirmBit, w * 0.865f, h * 0.705f, u * 0.185f, u * 0.185f, u * 0.052f,
            confirmGlyph, sub = GlyphKind.CONFIRM_SUB, tier = 2,
        )
        addRoundRect(
            cancelBit, w * 0.768f, h * 0.785f, u * 0.155f, u * 0.155f, u * 0.044f,
            cancelGlyph, sub = GlyphKind.BACK_SUB,
        )

        when (sceneKind) {
            TouchTable.SCENE_SONG_SELECT -> {
                addRoundRect(B_L, w * 0.155f, u * 0.105f, u * 0.165f, u * 0.074f, u * 0.026f, GlyphKind.SHOULDER_L, tier = 1)
                addRoundRect(B_R, w * 0.845f, u * 0.105f, u * 0.165f, u * 0.074f, u * 0.026f, GlyphKind.SHOULDER_R, tier = 1)
                addRoundRect(B_SELECT, w * 0.165f, h * 0.365f, u * 0.195f, u * 0.072f, u * 0.024f, GlyphKind.SELECT_MODE, tier = 1)
                addRoundRect(
                    B_SQ, w * 0.448f, u * 0.088f, u * 0.160f, u * 0.095f, u * 0.026f,
                    GlyphKind.FACE_SQ, sub = GlyphKind.STUDIO_SUB, tier = 1,
                )
                addRoundRect(
                    B_TRI, w * 0.552f, u * 0.088f, u * 0.160f, u * 0.095f, u * 0.026f,
                    GlyphKind.FACE_TRI, sub = GlyphKind.EFFECT_SUB, tier = 1,
                )
            }
            TouchTable.SCENE_MISSION -> {
                addRoundRect(
                    B_SQ, w * 0.448f, u * 0.088f, u * 0.155f, u * 0.095f, u * 0.026f,
                    GlyphKind.FACE_SQ, tier = 1,
                )
                addRoundRect(
                    B_TRI, w * 0.552f, u * 0.088f, u * 0.175f, u * 0.095f, u * 0.026f,
                    GlyphKind.FACE_TRI, sub = GlyphKind.SP_MISSION_SUB, tier = 1,
                )
            }
            TouchTable.SCENE_LOUNGE -> {
                addRoundRect(B_L, w * 0.155f, u * 0.105f, u * 0.165f, u * 0.074f, u * 0.026f, GlyphKind.SHOULDER_L, tier = 1)
                addRoundRect(B_R, w * 0.845f, u * 0.105f, u * 0.165f, u * 0.074f, u * 0.026f, GlyphKind.SHOULDER_R, tier = 1)
                addRoundRect(B_SQ, w * 0.448f, u * 0.088f, u * 0.145f, u * 0.090f, u * 0.026f, GlyphKind.FACE_SQ, tier = 1)
                addRoundRect(B_TRI, w * 0.552f, u * 0.088f, u * 0.145f, u * 0.090f, u * 0.026f, GlyphKind.FACE_TRI, tier = 1)
            }
            TouchTable.SCENE_GAMEPLAY_PAUSED -> {
                addRoundRect(B_L, w * 0.155f, u * 0.105f, u * 0.165f, u * 0.074f, u * 0.026f, GlyphKind.SHOULDER_L, tier = 1)
                addRoundRect(B_R, w * 0.845f, u * 0.105f, u * 0.165f, u * 0.074f, u * 0.026f, GlyphKind.SHOULDER_R, tier = 1)
                addRoundRect(B_START, w * 0.855f, h * 0.49f, u * 0.165f, u * 0.074f, u * 0.026f, GlyphKind.START_BTN)
            }
            TouchTable.SCENE_HOST_DIALOG_OPTIONS -> {
                addRoundRect(B_L, w * 0.155f, u * 0.105f, u * 0.165f, u * 0.074f, u * 0.026f, GlyphKind.SHOULDER_L, tier = 1)
                addRoundRect(B_R, w * 0.845f, u * 0.105f, u * 0.165f, u * 0.074f, u * 0.026f, GlyphKind.SHOULDER_R, tier = 1)
            }
        }
    }

    private fun buildClassicLayout(w: Float, h: Float, u: Float) {
        addRoundRect(B_L, w * 0.16f, u * 0.10f, u * 0.22f, u * 0.082f, u * 0.028f, GlyphKind.SHOULDER_L, tier = 1)
        addRoundRect(B_R, w * 0.84f, u * 0.10f, u * 0.22f, u * 0.082f, u * 0.028f, GlyphKind.SHOULDER_R, tier = 1)
        addRoundRect(B_SELECT, w * 0.285f, u * 0.10f, u * 0.135f, u * 0.064f, u * 0.022f, GlyphKind.SELECT_MODE)
        addRoundRect(B_START, w * 0.715f, u * 0.10f, u * 0.145f, u * 0.064f, u * 0.022f, GlyphKind.START_BTN)

        val dx = w * 0.175f
        val dy = h * 0.68f
        val arm = u * 0.145f
        val bw = u * 0.136f
        val bh = u * 0.138f
        val rr = u * 0.030f
        addRoundRect(B_UP, dx, dy - arm, bw, bh, rr, GlyphKind.ARROW_U, tier = 1)
        addRoundRect(B_DOWN, dx, dy + arm, bw, bh, rr, GlyphKind.ARROW_D)
        addRoundRect(B_LEFT, dx - arm, dy, bh, bw, rr, GlyphKind.ARROW_L)
        addRoundRect(B_RIGHT, dx + arm, dy, bh, bw, rr, GlyphKind.ARROW_R)

        // Horizontal 1D turntable rail on bottom-left center side
        val railW = u * 0.29f
        val railH = u * 0.095f
        ttControl = addTurntableRail(w * 0.36f, h - u * 0.09f, railW, railH, railH * 0.5f)

        val fx = w * 0.825f
        val fy = h * 0.68f
        val fsp = u * 0.150f
        val fr = u * 0.078f
        addCircle(B_TRI, fx, fy - fsp, fr, GlyphKind.FACE_TRI, tier = 1)
        addCircle(B_CIR, fx + fsp, fy, fr, GlyphKind.FACE_CIR)
        addCircle(B_CROSS, fx, fy + fsp, fr, GlyphKind.FACE_CROSS)
        addCircle(B_SQ, fx - fsp, fy, fr, GlyphKind.FACE_SQ)
    }

    private fun addRoundRect(
        bit: Int,
        cx: Float,
        cy: Float,
        bw: Float,
        bh: Float,
        corner: Float,
        glyph: GlyphKind,
        sub: GlyphKind = GlyphKind.NONE,
        tier: Int = 0,
    ) {
        val c = Control(bit, ShapeKind.ROUND_RECT, glyph, sub, tier)
        c.cx = cx
        c.cy = cy
        c.corner = corner
        c.hitPad = min(bw, bh) * 0.12f
        c.rect.set(cx - bw * 0.5f, cy - bh * 0.5f, cx + bw * 0.5f, cy + bh * 0.5f)
        controls.add(c)
    }

    private fun addCircle(
        bit: Int,
        cx: Float,
        cy: Float,
        rad: Float,
        glyph: GlyphKind,
        tier: Int = 0,
    ) {
        val c = Control(bit, ShapeKind.CIRCLE, glyph, GlyphKind.NONE, tier)
        c.cx = cx
        c.cy = cy
        c.radius = rad
        c.hitPad = rad * 0.18f
        c.rect.set(cx - rad, cy - rad, cx + rad, cy + rad)
        controls.add(c)
    }

    private fun addArcPetal(
        bit: Int,
        cx: Float,
        cy: Float,
        rIn: Float,
        rOut: Float,
        aStart: Float,
        aSweep: Float,
        glyph: GlyphKind,
        tier: Int = 0,
        noteTone: NoteTone = NoteTone.NONE,
    ) {
        val c = Control(bit, ShapeKind.ARC_SECTOR, glyph, GlyphKind.NONE, tier, noteTone)
        c.cx = cx
        c.cy = cy
        c.rIn = rIn
        c.rOut = rOut
        c.aStart = aStart
        c.aSweep = aSweep
        c.hitPad = (rOut - rIn) * 0.10f
        buildArcPath(c, cx, cy, rIn, rOut, aStart, aSweep)
        controls.add(c)
    }

    private fun addTurntableArc(
        cx: Float,
        cy: Float,
        rIn: Float,
        rOut: Float,
        aStart: Float,
        aSweep: Float,
    ): Control {
        val c = Control(0, ShapeKind.TURNTABLE_ARC, GlyphKind.NONE)
        c.cx = cx
        c.cy = cy
        c.rIn = rIn
        c.rOut = rOut
        c.aStart = aStart
        c.aSweep = aSweep
        c.hitPad = (rOut - rIn) * 0.24f
        buildArcPath(c, cx, cy, rIn, rOut, aStart, aSweep)
        controls.add(c)
        return c
    }

    private fun addTurntableRail(cx: Float, cy: Float, bw: Float, bh: Float, corner: Float): Control {
        val c = Control(0, ShapeKind.TURNTABLE_RAIL, GlyphKind.NONE)
        c.cx = cx
        c.cy = cy
        c.corner = corner
        c.hitPad = bh * 0.30f
        c.rect.set(cx - bw * 0.5f, cy - bh * 0.5f, cx + bw * 0.5f, cy + bh * 0.5f)
        controls.add(c)
        return c
    }

    private fun buildArcPath(c: Control, cx: Float, cy: Float, rIn: Float, rOut: Float, aStart: Float, aSweep: Float) {
        c.path.reset()
        tmpRect.set(cx - rOut, cy - rOut, cx + rOut, cy + rOut)
        c.path.arcTo(tmpRect, aStart, aSweep, true)
        tmpRect.set(cx - rIn, cy - rIn, cx + rIn, cy + rIn)
        c.path.arcTo(tmpRect, aStart + aSweep, -aSweep, false)
        c.path.close()
        c.path.computeBounds(c.rect, true)
    }

    private fun addPolarBridge(bit: Int, cx: Float, cy: Float, rMid: Float, angleDeg: Float, rad: Float) {
        val radAng = angleDeg * (PI / 180.0)
        val bx = cx + rMid * cos(radAng).toFloat()
        val by = cy + rMid * sin(radAng).toFloat()
        val c = Control(bit, ShapeKind.BRIDGE, GlyphKind.NONE)
        c.cx = bx
        c.cy = by
        c.radius = rad
        c.hitPad = 0f
        c.rect.set(bx - rad, by - rad, bx + rad, by + rad)
        controls.add(c)
    }

    // ---- Hit Testing ----

    private fun hitTestTurntable(x: Float, y: Float): Control? {
        val tt = ttControl ?: return null
        return if (hitControl(tt, x, y, tt.hitPad)) tt else null
    }

    private fun hitTestControl(x: Float, y: Float): Int {
        // 1) Chord bridges first so 1-thumb gap presses trigger multi-note chords reliably
        for (i in 0 until controls.size) {
            val c = controls[i]
            if (c.shape == ShapeKind.BRIDGE) {
                val dx = x - c.cx
                val dy = y - c.cy
                if (dx * dx + dy * dy <= c.radius * c.radius) return c.bit
            }
        }
        // 2) Exact geometry pass
        for (i in 0 until controls.size) {
            val c = controls[i]
            if (c.shape == ShapeKind.BRIDGE || c.shape == ShapeKind.TURNTABLE_ARC || c.shape == ShapeKind.TURNTABLE_RAIL) continue
            if (hitControl(c, x, y, 0f)) return c.bit
        }
        // 3) Padded pass
        for (i in 0 until controls.size) {
            val c = controls[i]
            if (c.shape == ShapeKind.BRIDGE || c.shape == ShapeKind.TURNTABLE_ARC || c.shape == ShapeKind.TURNTABLE_RAIL) continue
            if (hitControl(c, x, y, c.hitPad)) return c.bit
        }
        return 0
    }

    private fun hitControl(c: Control, x: Float, y: Float, pad: Float): Boolean {
        return when (c.shape) {
            ShapeKind.ROUND_RECT, ShapeKind.TURNTABLE_RAIL -> {
                x >= c.rect.left - pad && x <= c.rect.right + pad &&
                    y >= c.rect.top - pad && y <= c.rect.bottom + pad
            }
            ShapeKind.CIRCLE, ShapeKind.BRIDGE -> {
                val r = c.radius + pad
                val dx = x - c.cx
                val dy = y - c.cy
                dx * dx + dy * dy <= r * r
            }
            ShapeKind.ARC_SECTOR, ShapeKind.TURNTABLE_ARC -> {
                val dx = x - c.cx
                val dy = y - c.cy
                val r = hypot(dx, dy)
                if (r < c.rIn - pad || r > c.rOut + pad) return false
                var ang = (atan2(dy.toDouble(), dx.toDouble()) * 180.0 / PI).toFloat()
                val padDeg = (pad / ((c.rIn + c.rOut) * 0.5f).coerceAtLeast(1f)) * (180f / PI.toFloat())
                val start = c.aStart - padDeg
                val sweep = c.aSweep + padDeg * 2f
                while (ang < start) ang += 360f
                while (ang >= start + 360f) ang -= 360f
                ang <= start + sweep
            }
        }
    }

    // ---- Ultra-sensitive 1D Turntable X-axis ----

    private fun turntableCenterX(tt: Control): Float =
        if (tt.shape == ShapeKind.TURNTABLE_ARC) {
            val midRad = (tt.aStart + tt.aSweep * 0.5f) * (PI / 180.0)
            tt.cx + ((tt.rIn + tt.rOut) * 0.5f) * cos(midRad).toFloat()
        } else {
            tt.cx
        }

    private fun turntableHalfSpan(tt: Control): Float =
        if (tt.shape == ShapeKind.TURNTABLE_ARC) {
            val rMid = (tt.rIn + tt.rOut) * 0.5f
            val a0 = tt.aStart * (PI / 180.0)
            val a1 = (tt.aStart + tt.aSweep) * (PI / 180.0)
            (kotlin.math.abs(cos(a1) - cos(a0)).toFloat() * rMid * 0.5f).coerceAtLeast(dp(24f))
        } else {
            (tt.rect.width() * 0.42f).coerceAtLeast(dp(24f))
        }

    private fun updateTurntableDown(tt: Control, px: Float): Boolean {
        ttOriginX = px
        val midX = turntableCenterX(tt)
        val half = turntableHalfSpan(tt)
        val pos = ((px - midX) / half).coerceIn(-1f, 1f)
        ttVisualNorm = pos
        stickLx = when {
            pos <= -0.14f -> 0
            pos >= 0.14f -> 255
            else -> ANALOG_CENTER
        }
        return true
    }

    private fun updateTurntableMove(tt: Control, px: Float): Boolean {
        val prevLx = stickLx
        val dx = px - ttOriginX
        val deadPx = dp(5f)
        val followPx = dp(22f)

        if (dx <= -deadPx) {
            stickLx = 0
            if (dx < -followPx) ttOriginX = px + followPx
        } else if (dx >= deadPx) {
            stickLx = 255
            if (dx > followPx) ttOriginX = px - followPx
        }

        val midX = turntableCenterX(tt)
        val half = turntableHalfSpan(tt)
        ttVisualNorm = ((px - midX) / half).coerceIn(-1f, 1f)
        return stickLx != prevLx && stickLx != ANALOG_CENTER
    }

    // ---- Touch Handling ----

    override fun onTouchEvent(e: MotionEvent): Boolean {
        if (!padEnabled) return false
        val action = e.actionMasked
        var hapticNow = false

        when (action) {
            MotionEvent.ACTION_DOWN, MotionEvent.ACTION_POINTER_DOWN -> {
                val idx = e.actionIndex
                val pid = e.getPointerId(idx)
                val px = e.getX(idx)
                val py = e.getY(idx)
                val tt = hitTestTurntable(px, py)
                if (tt != null && ttPointerId == -1) {
                    ttPointerId = pid
                    if (updateTurntableDown(tt, px)) hapticNow = true
                } else {
                    val hit = hitTestControl(px, py)
                    if (hit == 0 && (sceneKind == TouchTable.SCENE_HOST_DIALOG_CONFIRM || sceneKind == TouchTable.SCENE_HOST_DIALOG_OPTIONS ||
                            sceneKind == TouchTable.SCENE_CALIB_DIALOG)) {
                        forwardHostDialogTap(px, py)
                    }
                }
            }
            MotionEvent.ACTION_UP, MotionEvent.ACTION_POINTER_UP -> {
                val idx = e.actionIndex
                val pid = e.getPointerId(idx)
                if (pid == ttPointerId) {
                    ttPointerId = -1
                    stickLx = ANALOG_CENTER
                    ttVisualNorm = 0f
                }
            }
            MotionEvent.ACTION_CANCEL -> {
                ttPointerId = -1
                stickLx = ANALOG_CENTER
                ttVisualNorm = 0f
            }
        }

        val upIdx = if (action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_POINTER_UP) e.actionIndex else -1
        var newMask = 0
        var ttSeen = false

        if (action != MotionEvent.ACTION_CANCEL) {
            for (i in 0 until e.pointerCount) {
                if (i == upIdx) continue
                val pid = e.getPointerId(i)
                val px = e.getX(i)
                val py = e.getY(i)
                if (pid == ttPointerId) {
                    ttSeen = true
                    val tt = ttControl
                    if (tt != null && updateTurntableMove(tt, px)) hapticNow = true
                } else {
                    val hit = hitTestControl(px, py)
                    newMask = newMask or hit
                }
            }
        }

        if (!ttSeen && ttPointerId != -1) {
            ttPointerId = -1
            stickLx = ANALOG_CENTER
            ttVisualNorm = 0f
        }

        val newlyPressed = newMask and mask.inv()
        if (newlyPressed != 0 || hapticNow) {
            vibrateTick()
        }

        mask = newMask
        emitState(force = false)
        requestRender()
        return true
    }

    private fun forwardHostDialogTap(vx: Float, vy: Float) {
        if (viewW <= 0 || viewH <= 0) return
        val s = min(viewW / TouchTable.PSP_W, viewH / TouchTable.PSP_H)
        val gw = TouchTable.PSP_W * s
        val gh = TouchTable.PSP_H * s
        val left = (viewW - gw) * 0.5f
        val top = (viewH - gh) * 0.5f
        val fx = (vx - left) / s
        val fy = (vy - top) / s
        if (fx in 0f..TouchTable.PSP_W && fy in 0f..TouchTable.PSP_H) {
            onHostDialogTap?.invoke(fx, fy)
        }
    }

    private fun emitState(force: Boolean) {
        if (force || mask != lastButtons || stickLx != lastLx) {
            lastButtons = mask
            lastLx = stickLx
            onStateChanged?.invoke(mask, stickLx, ANALOG_CENTER, 0)
        }
    }

    // ---- Haptics ----

    private fun vibrateWithEffect(vib: Vibrator, effect: VibrationEffect) {
        if (Build.VERSION.SDK_INT >= 33 && gameVibAttrs != null) {
            vib.vibrate(effect, gameVibAttrs)
        } else {
            @Suppress("DEPRECATION")
            vib.vibrate(effect, gameAudioAttrs)
        }
    }

    private fun vibrateTick() {
        val level = hapticsLevel
        if (level <= 0) return
        val now = SystemClock.uptimeMillis()
        val minInterval = when {
            supportsPrimitiveTick || hasAmpControl -> 20L
            level == 1 -> 38L
            level == 3 -> 55L
            else -> 45L
        }
        if (now - lastHapticMs < minInterval) return
        lastHapticMs = now

        if (level == 1 && !supportsPrimitiveTick && supportsEffectTick && hasAmpControl) {
            try {
                if (performHapticFeedback(HapticFeedbackConstants.CLOCK_TICK)) return
            } catch (_: Throwable) {
            }
        }

        val vib = vibrator
        val effect = levelEffects.getOrNull(level)
        if (vib != null && vib.hasVibrator() && effect != null) {
            try {
                vibrateWithEffect(vib, effect)
                return
            } catch (_: Throwable) {
            }
        }

        try {
            performHapticFeedback(HapticFeedbackConstants.KEYBOARD_TAP)
        } catch (_: Throwable) {
        }
    }

    // ---- Rendering ----

    private fun gameplayHintAlpha(): Float {
        if (touchLayout == "classic" || sceneKind != TouchTable.SCENE_GAMEPLAY_ACTIVE) return 1f
        val elapsed = SystemClock.uptimeMillis() - gameplayStartMs
        if (elapsed <= HINT_HOLD_MS) return 1f
        val fade = elapsed - HINT_HOLD_MS
        if (fade >= HINT_FADE_MS) return 0f
        return 1f - (fade.toFloat() / HINT_FADE_MS.toFloat())
    }

    private fun withAlpha(color: Int, factor: Float): Int {
        val a = (Color.alpha(color) * factor).toInt().coerceIn(0, 255)
        return Color.argb(a, Color.red(color), Color.green(color), Color.blue(color))
    }

    private fun drawControls(c: Canvas, hintAlpha: Float) {
        val u = min(viewW, viewH).toFloat()
        val strokeW = (u * 0.0044f).coerceAtLeast(2.5f)
        val inGameplay = sceneKind == TouchTable.SCENE_GAMEPLAY_ACTIVE

        for (i in 0 until controls.size) {
            val ctrl = controls[i]
            when (ctrl.shape) {
                ShapeKind.TURNTABLE_ARC -> {
                    drawTurntableArc(c, ctrl, u, strokeW)
                    continue
                }
                ShapeKind.TURNTABLE_RAIL -> {
                    drawTurntableRail(c, ctrl, u, strokeW)
                    continue
                }
                ShapeKind.BRIDGE -> {
                    val down = (mask and ctrl.bit) == ctrl.bit && ctrl.bit != 0
                    fillPaint.color = if (down) gpFillPressed else bridgeFill
                    strokePaint.color = bridgeEdge
                    strokePaint.strokeWidth = strokeW * 0.65f
                    val br = ctrl.radius * 0.44f
                    c.drawCircle(ctrl.cx, ctrl.cy, br, fillPaint)
                    c.drawCircle(ctrl.cx, ctrl.cy, br, strokePaint)
                    continue
                }
                else -> {}
            }

            val down = (mask and ctrl.bit) == ctrl.bit && ctrl.bit != 0
            if (inGameplay) {
                fillPaint.color = when {
                    down -> gpFillPressed
                    ctrl.noteTone == NoteTone.BLUE_NOTE -> gpFillBlue
                    ctrl.noteTone == NoteTone.FEVER_ARC -> gpFillFever
                    else -> gpFillDark
                }
                strokePaint.color = when {
                    down -> gpEdgePressed
                    ctrl.noteTone == NoteTone.BLUE_NOTE -> gpEdgeBlue
                    ctrl.noteTone == NoteTone.FEVER_ARC -> gpEdgeFever
                    else -> gpEdgeDark
                }
            } else {
                fillPaint.color = when {
                    down -> menuFillPressed
                    ctrl.tier == 2 -> menuFillAccent
                    ctrl.tier == 1 -> menuFillSecondary
                    else -> menuFillPrimary
                }
                strokePaint.color = when {
                    down -> menuEdgePressed
                    ctrl.tier > 0 -> menuEdgeAccent
                    else -> menuEdgeNormal
                }
            }
            strokePaint.strokeWidth = if (down) strokeW * 1.35f else strokeW
            shadowPaint.color = shadowColor

            when (ctrl.shape) {
                ShapeKind.ROUND_RECT -> {
                    tmpRect.set(ctrl.rect.left, ctrl.rect.top + strokeW, ctrl.rect.right, ctrl.rect.bottom + strokeW)
                    c.drawRoundRect(tmpRect, ctrl.corner, ctrl.corner, shadowPaint)
                    c.drawRoundRect(ctrl.rect, ctrl.corner, ctrl.corner, fillPaint)
                    c.drawRoundRect(ctrl.rect, ctrl.corner, ctrl.corner, strokePaint)
                }
                ShapeKind.CIRCLE -> {
                    c.drawCircle(ctrl.cx, ctrl.cy + strokeW, ctrl.radius, shadowPaint)
                    c.drawCircle(ctrl.cx, ctrl.cy, ctrl.radius, fillPaint)
                    c.drawCircle(ctrl.cx, ctrl.cy, ctrl.radius, strokePaint)
                }
                ShapeKind.ARC_SECTOR -> {
                    c.drawPath(ctrl.path, fillPaint)
                    c.drawPath(ctrl.path, strokePaint)
                    if (ctrl.noteTone == NoteTone.LEFT_RED_STRIPE || ctrl.noteTone == NoteTone.RIGHT_BLUE_STRIPE) {
                        val stripeCol = if (ctrl.noteTone == NoteTone.LEFT_RED_STRIPE) leftRedStripe else rightBlueStripe
                        val stripeR = ctrl.rIn + (ctrl.rOut - ctrl.rIn) * 0.17f
                        tmpRect.set(ctrl.cx - stripeR, ctrl.cy - stripeR, ctrl.cx + stripeR, ctrl.cy + stripeR)
                        strokePaint.color = stripeCol
                        strokePaint.strokeWidth = strokeW * 2.6f
                        c.drawArc(tmpRect, ctrl.aStart + ctrl.aSweep * 0.15f, ctrl.aSweep * 0.70f, false, strokePaint)
                    }
                }
                else -> {}
            }

            val isNotePetal = ctrl.noteTone == NoteTone.BLUE_NOTE ||
                ctrl.noteTone == NoteTone.LEFT_RED_STRIPE ||
                ctrl.noteTone == NoteTone.RIGHT_BLUE_STRIPE
            val glyphAlpha = if (isNotePetal) hintAlpha else 1f
            if (glyphAlpha > 0.01f) {
                drawControlGlyph(c, ctrl, u, down, glyphAlpha)
            }
        }
    }

    private fun drawTurntableArc(c: Canvas, tt: Control, u: Float, strokeW: Float) {
        val activeLeft = stickLx < 100
        val activeRight = stickLx > 156
        fillPaint.color = when {
            activeLeft -> ttFillLeft
            activeRight -> ttFillRight
            else -> ttFillIdle
        }
        strokePaint.color = when {
            activeLeft -> ttEdgeLeft
            activeRight -> ttEdgeRight
            else -> ttEdgeIdle
        }
        strokePaint.strokeWidth = if (activeLeft || activeRight) strokeW * 1.35f else strokeW
        c.drawPath(tt.path, fillPaint)
        c.drawPath(tt.path, strokePaint)

        // Curved rail track inside the arc (Candidate 3 look)
        val rMid = (tt.rIn + tt.rOut) * 0.50f
        tmpRect.set(tt.cx - rMid, tt.cy - rMid, tt.cx + rMid, tt.cy + rMid)
        strokePaint.color = ttRailLine
        strokePaint.strokeWidth = (strokeW * 0.7f).coerceAtLeast(1.5f)
        c.drawArc(tmpRect, tt.aStart + tt.aSweep * 0.16f, tt.aSweep * 0.68f, false, strokePaint)

        // Fine center sensitivity ticks
        val midDeg = tt.aStart + tt.aSweep * 0.5f
        val tickHalf = (tt.rOut - tt.rIn) * 0.14f
        strokePaint.color = ttTickLine
        strokePaint.strokeWidth = (strokeW * 0.55f).coerceAtLeast(1.2f)
        for (off in listOf(-24f, -16f, 16f, 24f)) {
            val rad = (midDeg + off) * (PI / 180.0)
            val cosA = cos(rad).toFloat()
            val sinA = sin(rad).toFloat()
            c.drawLine(
                tt.cx + (rMid - tickHalf) * cosA,
                tt.cy + (rMid - tickHalf) * sinA,
                tt.cx + (rMid + tickHalf) * cosA,
                tt.cy + (rMid + tickHalf) * sinA,
                strokePaint
            )
        }

        // Left & right directional arrows
        val arrowSz = u * 0.017f
        val leftRad = (tt.aStart + tt.aSweep * 0.11f) * (PI / 180.0)
        val rightRad = (tt.aStart + tt.aSweep * 0.89f) * (PI / 180.0)
        drawArrow(c, tt.cx + rMid * cos(leftRad).toFloat(), tt.cy + rMid * sin(leftRad).toFloat(), arrowSz, 0,
            if (activeLeft) Color.WHITE else withAlpha(inkWhite, 0.85f))
        drawArrow(c, tt.cx + rMid * cos(rightRad).toFloat(), tt.cy + rMid * sin(rightRad).toFloat(), arrowSz, 2,
            if (activeRight) Color.WHITE else withAlpha(inkWhite, 0.85f))

        // Sliding translucent vinyl knob (◎)
        val knobDeg = midDeg + ttVisualNorm.coerceIn(-1f, 1f) * (tt.aSweep * 0.34f)
        val knobRad = knobDeg * (PI / 180.0)
        val kx = tt.cx + rMid * cos(knobRad).toFloat()
        val ky = tt.cy + rMid * sin(knobRad).toFloat()
        val kr = (tt.rOut - tt.rIn) * 0.34f
        fillPaint.color = Color.argb(135, 42, 22, 68)
        c.drawCircle(kx, ky, kr, fillPaint)
        strokePaint.color = when {
            activeLeft -> ttEdgeLeft
            activeRight -> ttEdgeRight
            else -> Color.argb(225, 255, 92, 198)
        }
        strokePaint.strokeWidth = strokeW
        c.drawCircle(kx, ky, kr, strokePaint)
        strokePaint.color = Color.argb(155, 215, 150, 255)
        strokePaint.strokeWidth = (strokeW * 0.6f).coerceAtLeast(1.2f)
        c.drawCircle(kx, ky, kr * 0.62f, strokePaint)
        fillPaint.color = Color.argb(215, 242, 150, 255)
        c.drawCircle(kx, ky, kr * 0.24f, fillPaint)
    }

    private fun drawTurntableRail(c: Canvas, tt: Control, u: Float, strokeW: Float) {
        val activeLeft = stickLx < 100
        val activeRight = stickLx > 156
        fillPaint.color = when {
            activeLeft -> ttFillLeft
            activeRight -> ttFillRight
            else -> ttFillIdle
        }
        strokePaint.color = when {
            activeLeft -> ttEdgeLeft
            activeRight -> ttEdgeRight
            else -> ttEdgeIdle
        }
        strokePaint.strokeWidth = if (activeLeft || activeRight) strokeW * 1.35f else strokeW
        c.drawRoundRect(tt.rect, tt.corner, tt.corner, fillPaint)
        c.drawRoundRect(tt.rect, tt.corner, tt.corner, strokePaint)

        val cy = tt.rect.centerY()
        val pad = tt.rect.height() * 0.45f
        strokePaint.color = ttRailLine
        strokePaint.strokeWidth = (strokeW * 0.7f).coerceAtLeast(1.5f)
        c.drawLine(tt.rect.left + pad, cy, tt.rect.right - pad, cy, strokePaint)

        val arrowSz = u * 0.017f
        drawArrow(c, tt.rect.left + tt.rect.height() * 0.28f, cy, arrowSz, 0,
            if (activeLeft) Color.WHITE else withAlpha(inkWhite, 0.85f))
        drawArrow(c, tt.rect.right - tt.rect.height() * 0.28f, cy, arrowSz, 2,
            if (activeRight) Color.WHITE else withAlpha(inkWhite, 0.85f))

        val travel = (tt.rect.width() * 0.5f - pad).coerceAtLeast(1f)
        val kx = tt.rect.centerX() + ttVisualNorm.coerceIn(-1f, 1f) * travel
        val kr = tt.rect.height() * 0.36f
        fillPaint.color = Color.argb(145, 42, 22, 68)
        c.drawCircle(kx, cy, kr, fillPaint)
        strokePaint.color = Color.argb(225, 255, 92, 198)
        strokePaint.strokeWidth = strokeW
        c.drawCircle(kx, cy, kr, strokePaint)
        fillPaint.color = Color.argb(215, 242, 150, 255)
        c.drawCircle(kx, cy, kr * 0.26f, fillPaint)
    }

    private fun drawControlGlyph(c: Canvas, ctrl: Control, u: Float, down: Boolean, alphaFactor: Float) {
        val gcx: Float
        val gcy: Float
        if (ctrl.shape == ShapeKind.ARC_SECTOR) {
            val midDeg = ctrl.aStart + ctrl.aSweep * 0.5f
            val midRad = midDeg * (PI / 180.0)
            val rMid = (ctrl.rIn + ctrl.rOut) * (if (ctrl.glyph == GlyphKind.FEVER) 0.50f else 0.53f)
            gcx = ctrl.cx + rMid * cos(midRad).toFloat()
            gcy = ctrl.cy + rMid * sin(midRad).toFloat()
        } else {
            gcx = ctrl.cx
            gcy = if (ctrl.subGlyph != GlyphKind.NONE) ctrl.cy - ctrl.rect.height() * 0.14f else ctrl.cy
        }

        val sz = if (ctrl.shape == ShapeKind.ROUND_RECT && ctrl.subGlyph != GlyphKind.NONE) {
            min(u * 0.032f, ctrl.rect.height() * 0.25f)
        } else {
            u * 0.032f
        }
        val baseInk = when {
            ctrl.noteTone == NoteTone.BLUE_NOTE && !down -> inkBlue
            ctrl.noteTone == NoteTone.FEVER_ARC && !down -> Color.rgb(255, 246, 220)
            else -> inkWhite
        }
        val ink = withAlpha(baseInk, alphaFactor)

        // With a keyboard the menus' keys are fixed, whatever the gameplay map says.
        val menuKey = if (btnStyle != TouchTable.BTN_KEYBOARD) null else when (ctrl.subGlyph) {
            GlyphKind.CONFIRM_SUB -> "Enter" // i18n-ok
            GlyphKind.BACK_SUB -> "Esc" // i18n-ok
            GlyphKind.STUDIO_SUB -> "Ctrl" // i18n-ok
            GlyphKind.EFFECT_SUB, GlyphKind.SP_MISSION_SUB -> "Tab" // i18n-ok
            else -> null
        }
        if (menuKey != null) drawCenteredLabel(c, gcx, gcy, menuKey, u * 0.030f, ink)
        else when (ctrl.glyph) {
            GlyphKind.ARROW_L -> drawArrow(c, gcx, gcy, sz, 0, ink)
            GlyphKind.ARROW_U -> drawArrow(c, gcx, gcy, sz, 1, ink)
            GlyphKind.ARROW_R -> drawArrow(c, gcx, gcy, sz, 2, ink)
            GlyphKind.ARROW_D -> drawArrow(c, gcx, gcy, sz, 3, ink)
            GlyphKind.FACE_SQ -> drawFaceGlyph(c, gcx, gcy, sz, 2, ink, alphaFactor)
            GlyphKind.FACE_TRI -> drawFaceGlyph(c, gcx, gcy, sz, 3, ink, alphaFactor)
            GlyphKind.FACE_CIR -> drawFaceGlyph(c, gcx, gcy, sz, 1, ink, alphaFactor)
            GlyphKind.FACE_CROSS -> drawFaceGlyph(c, gcx, gcy, sz, 0, ink, alphaFactor)
            GlyphKind.SHOULDER_L -> drawCenteredLabel(c, gcx, gcy, shoulderLabel(false), u * 0.030f, ink)
            GlyphKind.SHOULDER_R -> drawCenteredLabel(c, gcx, gcy, shoulderLabel(true), u * 0.030f, ink)
            GlyphKind.FEVER -> drawCenteredLabel(c, gcx, gcy, "FEVER", u * 0.028f, ink) // i18n-ok
            GlyphKind.SELECT_MODE -> drawCenteredLabel(c, gcx, gcy, selectLabel(), u * 0.024f, ink)
            GlyphKind.START_BTN -> drawCenteredLabel(c, gcx, gcy, startLabel(), u * 0.024f, ink)
            GlyphKind.PAUSE_ICON -> {
                val bw = u * 0.011f
                val bh = u * 0.021f
                val gap = u * 0.009f
                glyphFillPaint.color = ink
                c.drawRoundRect(gcx - gap - bw, gcy - bh, gcx - gap, gcy + bh, 3f, 3f, glyphFillPaint)
                c.drawRoundRect(gcx + gap, gcy - bh, gcx + gap + bw, gcy + bh, 3f, 3f, glyphFillPaint)
            }
            else -> {}
        }

        if (ctrl.subGlyph != GlyphKind.NONE) {
            val subText = when (ctrl.subGlyph) {
                GlyphKind.CONFIRM_SUB -> "OK"       // i18n-ok
                GlyphKind.BACK_SUB -> "BACK"        // i18n-ok
                GlyphKind.STUDIO_SUB -> "STUDIO"    // i18n-ok
                GlyphKind.EFFECT_SUB -> "EFFECT"    // i18n-ok
                GlyphKind.SP_MISSION_SUB -> "SP.MSN" // i18n-ok
                else -> ""
            }
            if (subText.isNotEmpty()) {
                subTextPaint.textSize = min(u * 0.018f, ctrl.rect.height() * 0.19f)
                subTextPaint.color = if (down) Color.WHITE else inkAmber
                val sy = ctrl.cy + ctrl.rect.height() * 0.27f
                val dy = sy - (subTextPaint.ascent() + subTextPaint.descent()) * 0.5f
                c.drawText(subText, ctrl.cx, dy, subTextPaint)
            }
        }
    }

    private fun drawArrow(c: Canvas, cx: Float, cy: Float, r: Float, dir: Int, color: Int) {
        tmpPath.reset()
        when (dir) {
            0 -> {
                tmpPath.moveTo(cx - r, cy)
                tmpPath.lineTo(cx + r * 0.72f, cy - r * 0.85f)
                tmpPath.lineTo(cx + r * 0.72f, cy + r * 0.85f)
            }
            1 -> {
                tmpPath.moveTo(cx, cy - r)
                tmpPath.lineTo(cx - r * 0.85f, cy + r * 0.72f)
                tmpPath.lineTo(cx + r * 0.85f, cy + r * 0.72f)
            }
            2 -> {
                tmpPath.moveTo(cx + r, cy)
                tmpPath.lineTo(cx - r * 0.72f, cy - r * 0.85f)
                tmpPath.lineTo(cx - r * 0.72f, cy + r * 0.85f)
            }
            else -> {
                tmpPath.moveTo(cx, cy + r)
                tmpPath.lineTo(cx - r * 0.85f, cy - r * 0.72f)
                tmpPath.lineTo(cx + r * 0.85f, cy - r * 0.72f)
            }
        }
        tmpPath.close()
        glyphFillPaint.color = color
        c.drawPath(tmpPath, glyphFillPaint)
    }

    /** sym: 0=Cross/A/B, 1=Circle/B/A, 2=Square/X/Y, 3=Triangle/Y/X */
    private fun drawFaceGlyph(c: Canvas, cx: Float, cy: Float, r: Float, sym: Int, defaultInk: Int, alphaFactor: Float) {
        if (btnStyle == TouchTable.BTN_KEYBOARD && (sym == 1 || sym == 2)) { // the default keys of the songs
            drawCenteredLabel(c, cx, cy, if (sym == 1) "X" else "A", r * 1.45f, defaultInk) // i18n-ok
            return
        }
        if (btnStyle == TouchTable.BTN_XBOX || btnStyle == TouchTable.BTN_STEAMDECK || btnStyle == TouchTable.BTN_NINTENDO) {
            val col = if (btnStyle == TouchTable.BTN_XBOX) withAlpha(xboxColor(sym), alphaFactor) else defaultInk
            drawCenteredLabel(c, cx, cy, faceText(sym), r * 1.45f, col)
            return
        }
        glyphStrokePaint.color = defaultInk
        glyphStrokePaint.strokeWidth = (r * 0.20f).coerceAtLeast(3.0f)
        when (sym) {
            0 -> {
                val s = r * 0.76f
                c.drawLine(cx - s, cy - s, cx + s, cy + s, glyphStrokePaint)
                c.drawLine(cx + s, cy - s, cx - s, cy + s, glyphStrokePaint)
            }
            1 -> c.drawCircle(cx, cy, r * 0.85f, glyphStrokePaint)
            2 -> {
                val s = r * 0.76f
                c.drawRect(cx - s, cy - s, cx + s, cy + s, glyphStrokePaint)
            }
            else -> {
                tmpPath.reset()
                tmpPath.moveTo(cx, cy - r * 0.88f)
                tmpPath.lineTo(cx - r * 0.88f, cy + r * 0.74f)
                tmpPath.lineTo(cx + r * 0.88f, cy + r * 0.74f)
                tmpPath.close()
                c.drawPath(tmpPath, glyphStrokePaint)
            }
        }
    }

    private fun xboxColor(sym: Int): Int = when (sym) {
        0 -> Color.rgb(108, 198, 76)  // A green
        1 -> Color.rgb(238, 72, 64)   // B red
        2 -> Color.rgb(72, 152, 248)  // X blue
        else -> Color.rgb(242, 194, 48) // Y yellow
    }

    private fun faceText(sym: Int): String = when (btnStyle) {
        TouchTable.BTN_XBOX, TouchTable.BTN_STEAMDECK -> when (sym) {
            0 -> "A"; 1 -> "B"; 2 -> "X"; else -> "Y" // i18n-ok
        }
        TouchTable.BTN_NINTENDO -> when (sym) {
            0 -> "B"; 1 -> "A"; 2 -> "Y"; else -> "X" // i18n-ok
        }
        else -> when (sym) {
            0 -> "✕"; 1 -> "○"; 2 -> "□"; else -> "△" // i18n-ok
        }
    }

    private fun shoulderLabel(right: Boolean): String = when (btnStyle) {
        TouchTable.BTN_KEYBOARD -> "Shift" // i18n-ok
        TouchTable.BTN_XBOX -> if (right) "RB" else "LB" // i18n-ok
        TouchTable.BTN_STEAMDECK -> if (right) "R1" else "L1" // i18n-ok
        TouchTable.BTN_NINTENDO -> if (right) "R" else "L" // i18n-ok
        else -> if (right) "R1" else "L1" // i18n-ok
    }

    private fun selectLabel(): String = when (btnStyle) {
        TouchTable.BTN_KEYBOARD -> "Bksp" // i18n-ok
        TouchTable.BTN_XBOX, TouchTable.BTN_STEAMDECK -> "VIEW" // i18n-ok
        TouchTable.BTN_NINTENDO -> "-" // i18n-ok
        else -> "SELECT" // i18n-ok
    }

    private fun startLabel(): String = when (btnStyle) {
        TouchTable.BTN_KEYBOARD -> "Enter" // i18n-ok
        TouchTable.BTN_XBOX, TouchTable.BTN_STEAMDECK -> "MENU" // i18n-ok
        TouchTable.BTN_NINTENDO -> "+" // i18n-ok
        else -> "START" // i18n-ok
    }

    private fun drawCenteredLabel(c: Canvas, cx: Float, cy: Float, text: String, sizePx: Float, color: Int) {
        textPaint.textSize = sizePx
        textPaint.color = color
        val ty = cy - (textPaint.ascent() + textPaint.descent()) * 0.5f
        c.drawText(text, cx, ty, textPaint)
    }
}
