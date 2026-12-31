package io.emotionalsense.p3

import android.content.Context
import android.content.Intent
import android.graphics.Color
import android.graphics.drawable.GradientDrawable
import android.hardware.input.InputManager
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.view.Gravity
import android.view.InputDevice
import android.view.KeyEvent
import android.view.MotionEvent
import android.view.SurfaceHolder
import android.view.View
import android.view.ViewGroup
import android.view.WindowManager
import android.widget.ImageButton
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.RelativeLayout
import org.libsdl.app.SDLActivity
import java.util.Locale

class GameActivity : SDLActivity(), InputManager.InputDeviceListener {

    companion object {
        const val EXTRA_RENDERER = "renderer"
        const val EXTRA_EDITION = "edition"
        const val EXTRA_INTERNAL_SCALE = "internal_scale"
        const val EXTRA_TEX_FILTER = "tex_filter"
        const val EXTRA_PRESENT_FILTER = "present_filter"
        const val EXTRA_AA = "aa"
        const val EXTRA_TEX_UPSCALE = "tex_upscale"
        const val EXTRA_HIGH_FPS = "high_fps"
        const val EXTRA_HIGH_FPS_EFFECTS = "high_fps_effects"
        const val EXTRA_HIGH_FPS_RATE = "high_fps_rate"
        const val EXTRA_BGA_SMOOTH = "bga_smooth"
        const val EXTRA_VIDEO_UPSCALE = "video_upscale"
        const val EXTRA_SUBPIXEL = "subpixel"
        const val EXTRA_CONFIRM = "confirm"
        const val EXTRA_FEVER = "fever"
        const val EXTRA_SPEED = "speed"
        const val EXTRA_SCORE = "score"
        const val EXTRA_BUTTONS = "buttons"
        const val EXTRA_TRIGGERS_2T = "triggers_2t"
        const val EXTRA_KEYMAP = "keymap"
        const val EXTRA_UNLOCK = "unlock"
        const val EXTRA_UNLOCK_ITEMS = "unlock_items"
        const val EXTRA_AUDIO_LATENCY_MS = "audio_latency_ms"
        const val EXTRA_AUDIO_OUTPUT = "audio_output"
        const val EXTRA_KEYSOUNDS = "keysounds"
        const val EXTRA_AUDIO_OFFSET = "audio_offset"
        const val EXTRA_VIDEO_OFFSET = "video_offset"
        const val EXTRA_CALIBRATE = "calibrate"
        const val EXTRA_VERBOSE = "verbose"
        const val EXTRA_PERF = "perf"
        const val EXTRA_AUDIO_DRIVER = "audio_driver"
        const val EXTRA_MIN_DELAY = "min_delay"
        const val EXTRA_TOUCH_MODE = "touch_mode"
        const val EXTRA_TOUCH_LAYOUT = "touch_layout"
        const val EXTRA_TOUCH_HAPTICS = "touch_haptics"
        const val EXTRA_TOUCH_HEIGHT = "touch_height"
        const val EXTRA_TOUCH_SIDE = "touch_side"

        // Texture dump extras (TexPack.kt)
        const val EXTRA_DUMP_DATA = "dump_data"
        const val EXTRA_DUMP_OUT = "dump_out"
        const val EXTRA_DUMP_SCRIPT = "dump_script"
        const val EXTRA_DUMP_POKE = "dump_poke"
        const val EXTRA_DUMP_FRAMES = "dump_frames"
        const val EXTRA_DUMP_ENV = "dump_env"
        const val DUMP_FINISHED = ".finished"

        @JvmStatic
        external fun nativeSetTouchState(buttons: Int, lx: Int, ly: Int, triggers: Int)

        @JvmStatic
        external fun nativeGetTouchContext(): Int

        @JvmStatic
        external fun nativeHostDialogTap(x: Float, y: Float)

        @JvmStatic
        external fun nativeOnTitle(): Boolean

        @JvmStatic
        external fun nativeOpenOptions()

        private fun safeHostDialogTap(x: Float, y: Float) {
            try {
                nativeHostDialogTap(x, y)
            } catch (_: UnsatisfiedLinkError) {
            }
        }

        private fun safeGetTouchContext(): Int = try {
            nativeGetTouchContext()
        } catch (_: UnsatisfiedLinkError) {
            -1
        }

        private fun safeSetTouchState(buttons: Int, lx: Int, ly: Int, triggers: Int) {
            try {
                nativeSetTouchState(buttons, lx, ly, triggers)
            } catch (_: UnsatisfiedLinkError) {
            }
        }

        private fun safeOnTitle(): Boolean = try {
            nativeOnTitle()
        } catch (_: UnsatisfiedLinkError) {
            false
        }

        private fun safeOpenOptions() {
            try {
                nativeOpenOptions()
            } catch (_: UnsatisfiedLinkError) {
            }
        }
    }

    private val edition: String get() = intent?.getStringExtra(EXTRA_EDITION)?.takeIf { Edition.get(it) != null } ?: Edition.DEFAULT
    private val dumpOut: String? get() = intent?.getStringExtra(EXTRA_DUMP_OUT)

    private var touchOverlay: TouchControlsOverlay? = null
    private var titleBar: LinearLayout? = null
    private var touchMode: String = "auto"
    private var touchLayout: String = "adaptive"
    private var touchHaptics: String = "medium"
    private var gamepadInputSeen = false
    private var inputManager: InputManager? = null

    private val contextHandler = Handler(Looper.getMainLooper())
    private val contextPoll = object : Runnable {
        override fun run() {
            val ctx = safeGetTouchContext()
            val ov = touchOverlay
            if (ov != null && ov.visibility == View.VISIBLE) {
                ov.updateContext(ctx)
            }
            val bar = titleBar
            if (bar != null) {
                val isV2 = ctx >= 0 && (ctx and TouchTable.V2_MARKER) != 0
                val show = if (isV2 && (ctx and TouchTable.VALID_BIT) != 0) {
                    (ctx and 0xF) == TouchTable.SCENE_BOOT_OR_TITLE && safeOnTitle()
                } else {
                    safeOnTitle()
                }
                val want = if (show) View.VISIBLE else View.GONE
                if (bar.visibility != want) bar.visibility = want
            }
            contextHandler.postDelayed(this, 80L)
        }
    }

    override fun getLibraries(): Array<String> = arrayOf("SDL2", "avutil", "avcodec")

    override fun loadLibraries() {
        super.loadLibraries()
        val soFile = GameModulePackager.getInstalledModuleSo(this, edition)
        if (soFile != null) {
            System.load(soFile.absolutePath)
        }
    }

    override fun getMainSharedObject(): String {
        val soFile = GameModulePackager.getInstalledModuleSo(this, edition)
            ?: throw IllegalStateException(
                "Game module ${GameModulePackager.MODULE_PACKAGE} is not installed"
            )
        return soFile.absolutePath
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        touchMode = intent?.getStringExtra(EXTRA_TOUCH_MODE) ?: "auto"
        touchLayout = intent?.getStringExtra(EXTRA_TOUCH_LAYOUT) ?: "adaptive"
        touchHaptics = intent?.getStringExtra(EXTRA_TOUCH_HAPTICS) ?: "medium"

        if (!mBrokenLibraries) {
            applyLaunchEnvironment()
            if (dumpOut != null) {
                window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
            }

            if (mLayout != null && dumpOut == null) {
                val btnStyle = when (intent?.getStringExtra(EXTRA_BUTTONS)) {
                    "xbox" -> TouchTable.BTN_XBOX
                    "switch" -> TouchTable.BTN_NINTENDO
                    "steamdeck" -> TouchTable.BTN_STEAMDECK
                    "keyboard" -> TouchTable.BTN_KEYBOARD
                    else -> TouchTable.BTN_PLAYSTATION
                }
                val confirmExtra = intent?.getStringExtra(EXTRA_CONFIRM) ?: "auto"
                val initialSwap = when (confirmExtra) {
                    "cross" -> true
                    "circle" -> false
                    else -> edition.startsWith("us")
                }
                val hapticsLevel = when (touchHaptics) {
                    "off" -> 0
                    "low" -> 1
                    "high" -> 3
                    else -> 2
                }
                val overlay = TouchControlsOverlay(
                    context = this,
                    touchLayout = touchLayout,
                    initialHapticsLevel = hapticsLevel,
                    initialStyle = btnStyle,
                    initialConfirmSwap = initialSwap,
                ).apply {
                    onStateChanged = { buttons, lx, ly, triggers ->
                        safeSetTouchState(buttons, lx, ly, triggers)
                    }
                    onHostDialogTap = { x, y ->
                        safeHostDialogTap(x, y)
                    }
                }
                touchOverlay = overlay
                overlay.raise = intent?.getIntExtra(EXTRA_TOUCH_HEIGHT, 0) ?: 0
                overlay.side = intent?.getIntExtra(EXTRA_TOUCH_SIDE, 0) ?: 0
                mLayout.addView(
                    overlay,
                    RelativeLayout.LayoutParams(
                        ViewGroup.LayoutParams.MATCH_PARENT,
                        ViewGroup.LayoutParams.MATCH_PARENT
                    )
                )

                val bar = buildTitleOverlayBar()
                titleBar = bar
                val lp = RelativeLayout.LayoutParams(
                    ViewGroup.LayoutParams.WRAP_CONTENT,
                    ViewGroup.LayoutParams.WRAP_CONTENT
                ).apply {
                    addRule(RelativeLayout.ALIGN_PARENT_TOP)
                    addRule(RelativeLayout.CENTER_HORIZONTAL)
                    topMargin = dp(8)
                }
                mLayout.addView(bar, lp)
            }

            mSurface?.holder?.addCallback(object : SurfaceHolder.Callback {
                override fun surfaceCreated(holder: SurfaceHolder) {
                    touchOverlay?.redraw("surface created")
                }
                override fun surfaceChanged(holder: SurfaceHolder, format: Int, width: Int, height: Int) {
                    touchOverlay?.redraw("surface changed ${width}x$height format $format")
                }
                override fun surfaceDestroyed(holder: SurfaceHolder) {
                    touchOverlay?.redraw("surface destroyed")
                }
            })

            inputManager = (getSystemService(Context.INPUT_SERVICE) as? InputManager)?.also {
                it.registerInputDeviceListener(this, null)
            }
            updateTouchOverlayVisibility()
        }
    }

    private fun dp(v: Int): Int = (v * resources.displayMetrics.density + 0.5f).toInt()

    private fun buildTitleOverlayBar(): LinearLayout {
        val bar = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            visibility = View.GONE
            setPadding(dp(6), dp(4), dp(6), dp(4))
            background = GradientDrawable().apply {
                shape = GradientDrawable.RECTANGLE
                cornerRadius = dp(22).toFloat()
                setColor(Color.parseColor("#A812161E"))
                setStroke(dp(1), Color.parseColor("#66FFFFFF"))
            }
        }
        val optBtn = ImageButton(this).apply {
            layoutParams = LinearLayout.LayoutParams(dp(40), dp(40))
            setImageResource(R.drawable.ic_ingame_options)
            scaleType = ImageView.ScaleType.CENTER_INSIDE
            val pad = dp(8)
            setPadding(pad, pad, pad, pad)
            setBackgroundColor(Color.TRANSPARENT)
            contentDescription = Txt.s(R.string.ui_options)
            setOnClickListener { safeOpenOptions() }
        }
        bar.addView(optBtn)
        return bar
    }

    private fun applyDumpEnvironment(out: String) {
        val data = java.io.File(filesDir, "textures-disabled").absolutePath
        mapOf(
            "EMOTIONALSENSE_CONFIRM" to "circle", "EMOTIONALSENSE_POLL" to "scene", "EMOTIONALSENSE_CLOCK" to "virtual",
            "EMOTIONALSENSE_TEX_PACK" to data, "EMOTIONALSENSE_CRASH" to "0",
            "SDL_AUDIODRIVER" to "dummy", "SDL_VIDEODRIVER" to "dummy",
            "EMOTIONALSENSE_TEX_DUMP" to out,
            "EMOTIONALSENSE_SCRIPT" to "@" + (intent?.getStringExtra(EXTRA_DUMP_SCRIPT) ?: ""),
            "EMOTIONALSENSE_POKE" to (intent?.getStringExtra(EXTRA_DUMP_POKE) ?: "")
        ).forEach { (k, v) -> nativeSetenv(k, v) }
        intent?.getStringExtra(EXTRA_DUMP_ENV)?.split(';')?.forEach { kv ->
            val i = kv.indexOf('='); if (i > 0) nativeSetenv(kv.substring(0, i), kv.substring(i + 1))
        }
    }

    private fun applyLaunchEnvironment() {
        dumpOut?.let { applyDumpEnvironment(it); return }
        val internalScale = intent?.getStringExtra(EXTRA_INTERNAL_SCALE) ?: "auto"
        nativeSetenv("EMOTIONALSENSE_INTERNAL_SCALE", internalScale)

        intent?.getStringExtra(EXTRA_HIGH_FPS_RATE)?.let { nativeSetenv("EMOTIONALSENSE_HIGH_FPS_RATE", it) }

        if (java.io.File(filesDir, "textures").isDirectory) {
            val queue = java.io.File(filesDir, "texqueue")
            queue.mkdirs()
            nativeSetenv("EMOTIONALSENSE_TEX_QUEUE", queue.absolutePath)
            nativeSetenv("EMOTIONALSENSE_TEX_PACK", java.io.File(filesDir, "textures").absolutePath)
        }

        val bgaSmooth = intent?.getStringExtra(EXTRA_BGA_SMOOTH) ?: "0"
        nativeSetenv("EMOTIONALSENSE_BGA_SMOOTH", bgaSmooth)
        nativeSetenv("EMOTIONALSENSE_VIDEO_FSR", if (intent?.getStringExtra(EXTRA_VIDEO_UPSCALE) == "off") "0" else "1")
        nativeSetenv("EMOTIONALSENSE_LAUNCHER_BACK", "1")

        val subpixel = intent?.getBooleanExtra(EXTRA_SUBPIXEL, true) ?: true
        nativeSetenv("EMOTIONALSENSE_SUBPIXEL", if (subpixel) "1" else "0")

        val unlock = intent?.getBooleanExtra(EXTRA_UNLOCK, true) ?: true
        nativeSetenv("EMOTIONALSENSE_UNLOCK", if (unlock) "1" else "0")

        val unlockItems = intent?.getBooleanExtra(EXTRA_UNLOCK_ITEMS, true) ?: true
        nativeSetenv("EMOTIONALSENSE_UNLOCK_ITEMS", if (unlockItems) "1" else "0")

        val latencyMs = intent?.getIntExtra(EXTRA_AUDIO_LATENCY_MS, 0) ?: 0
        if (latencyMs > 0) {   // 0 = Auto: the toolkit's own buffer
            nativeSetenv("EMOTIONALSENSE_AUDIO_LATENCY_MS", latencyMs.coerceIn(10, 500).toString())
        }

        if (intent?.getBooleanExtra(EXTRA_VERBOSE, false) == true) {
            nativeSetenv("EMOTIONALSENSE_LOG", "1")
        }
        val audioDriver = intent?.getStringExtra(EXTRA_AUDIO_DRIVER) ?: "auto"
        if (audioDriver == "aaudio" || audioDriver == "openslES") {
            nativeSetenv("SDL_AUDIODRIVER", audioDriver)
        }
        if (intent?.getBooleanExtra(EXTRA_PERF, false) == true) {
            nativeSetenv("EMOTIONALSENSE_PERF", "1")
        }
        val minDelay = intent?.getIntExtra(EXTRA_MIN_DELAY, 0) ?: 0
        if (minDelay > 0) {
            nativeSetenv("EMOTIONALSENSE_MIN_DELAY_US", minDelay.toString())
            nativeSetenv("EMOTIONALSENSE_HOST_TICK_US", minDelay.toString())
        }

        val locale = Locale.getDefault()
        val lang = locale.language.orEmpty()
        if (lang.isNotEmpty()) {
            nativeSetenv("LANG", lang)
            val esLang = when (lang) {
                "pt" -> "pt-BR"
                "es", "ja", "ko", "en" -> lang
                else -> "en"
            }
            nativeSetenv("EMOTIONALSENSE_LANG", esLang)
        }

        val envFile = java.io.File(filesDir, "es_env.txt")
        if (envFile.isFile) {
            envFile.readLines().forEach { line ->
                val t = line.trim()
                val eq = t.indexOf('=')
                if (t.isNotEmpty() && !t.startsWith("#") && eq > 0) {
                    nativeSetenv(t.substring(0, eq).trim(), t.substring(eq + 1).trim())
                }
            }
        }
    }

    private fun disableTransition(open: Boolean) {
        if (Build.VERSION.SDK_INT >= 34) {
            overrideActivityTransition(
                if (open) OVERRIDE_TRANSITION_OPEN else OVERRIDE_TRANSITION_CLOSE,
                0,
                0,
                Color.BLACK
            )
        } else {
            @Suppress("DEPRECATION")
            overridePendingTransition(0, 0)
        }
    }

    @Suppress("unused")
    fun openLauncherFromGame() {
        runOnUiThread { openLauncherSettings() }
    }

    @Suppress("unused")
    fun restartFromGame() {
        runOnUiThread {
            contextHandler.removeCallbacks(contextPoll)
            touchOverlay?.resetState()
            safeSetTouchState(0, 128, 128, 0)
            val i = Intent().setClassName(this, LauncherActivity.RELAUNCH_ALIAS).apply {
                addFlags(
                    Intent.FLAG_ACTIVITY_NEW_TASK or
                        Intent.FLAG_ACTIVITY_CLEAR_TOP or
                        Intent.FLAG_ACTIVITY_SINGLE_TOP or
                        Intent.FLAG_ACTIVITY_NO_ANIMATION
                )
                putExtra(LauncherActivity.EXTRA_RELAUNCH_EDITION, edition)
                putExtra(LauncherActivity.EXTRA_SKIP_OPENING, true)
                putExtra(EXTRA_TOUCH_MODE, touchMode)
                putExtra(EXTRA_TOUCH_LAYOUT, touchLayout)
                putExtra(EXTRA_TOUCH_HAPTICS, touchHaptics)
            }
            startActivity(i)
            finishAndRemoveTask()
            disableTransition(open = false)
            contextHandler.postDelayed({ android.os.Process.killProcess(android.os.Process.myPid()) }, 80L)
        }
    }

    private fun openLauncherSettings() {
        contextHandler.removeCallbacks(contextPoll)
        touchOverlay?.resetState()
        safeSetTouchState(0, 128, 128, 0)
        val settingsIntent = Intent().setClassName(this, LauncherActivity.RELAUNCH_ALIAS).apply {
            putExtra(LauncherActivity.EXTRA_OPEN_SETTINGS, true)
            addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP or Intent.FLAG_ACTIVITY_SINGLE_TOP)
        }
        startActivity(settingsIntent)
        finishAndRemoveTask()
        contextHandler.postDelayed({ android.os.Process.killProcess(android.os.Process.myPid()) }, 150L)
    }

    override fun onResume() {
        super.onResume()
        updateTouchOverlayVisibility()
        touchOverlay?.redraw("resume")
        if (dumpOut == null) {
            contextHandler.removeCallbacks(contextPoll)
            contextHandler.post(contextPoll)
        }
    }

    override fun onTrimMemory(level: Int) {
        super.onTrimMemory(level)
        touchOverlay?.redraw("trim memory $level")
    }

    override fun onWindowFocusChanged(hasFocus: Boolean) {
        super.onWindowFocusChanged(hasFocus)
        touchOverlay?.redraw("activity focus $hasFocus")
    }

    override fun onPause() {
        contextHandler.removeCallbacks(contextPoll)
        touchOverlay?.resetState()
        safeSetTouchState(0, 128, 128, 0)
        super.onPause()
    }

    override fun onDestroy() {
        contextHandler.removeCallbacks(contextPoll)
        inputManager?.unregisterInputDeviceListener(this)
        inputManager = null
        super.onDestroy()
        dumpOut?.let {
            java.io.File(it, DUMP_FINISHED).writeText("ok\n")
            android.os.Process.killProcess(android.os.Process.myPid())
        }
    }

    override fun onInputDeviceAdded(deviceId: Int) = updateTouchOverlayVisibility()

    override fun onInputDeviceRemoved(deviceId: Int) {
        gamepadInputSeen = false
        updateTouchOverlayVisibility()
    }

    override fun onInputDeviceChanged(deviceId: Int) = updateTouchOverlayVisibility()

    private fun isGamepadSource(source: Int): Boolean =
        (source and InputDevice.SOURCE_GAMEPAD) == InputDevice.SOURCE_GAMEPAD ||
            (source and InputDevice.SOURCE_JOYSTICK) == InputDevice.SOURCE_JOYSTICK

    private fun noteGamepadEvent(device: InputDevice?, source: Int, keyCode: Int = KeyEvent.KEYCODE_UNKNOWN) {
        if (touchMode != "auto" || gamepadInputSeen) return
        if (device != null && device.isVirtual) return
        if (isGamepadSource(source) || (keyCode != KeyEvent.KEYCODE_UNKNOWN && KeyEvent.isGamepadButton(keyCode))) {
            gamepadInputSeen = true
            updateTouchOverlayVisibility()
        }
    }

    override fun dispatchKeyEvent(event: KeyEvent): Boolean {
        noteGamepadEvent(event.device, event.source, event.keyCode)
        return super.dispatchKeyEvent(event)
    }

    override fun dispatchGenericMotionEvent(event: MotionEvent): Boolean {
        noteGamepadEvent(event.device, event.source)
        return super.dispatchGenericMotionEvent(event)
    }

    private fun hasPhysicalGamepad(): Boolean {
        for (id in InputDevice.getDeviceIds()) {
            val dev = InputDevice.getDevice(id) ?: continue
            if (dev.isVirtual) continue
            val src = dev.sources
            if (isGamepadSource(src)) return true
            if (dev.hasKeys(
                    KeyEvent.KEYCODE_BUTTON_A,
                    KeyEvent.KEYCODE_BUTTON_B,
                    KeyEvent.KEYCODE_BUTTON_X,
                    KeyEvent.KEYCODE_BUTTON_Y
                ).all { it }
            ) return true
        }
        return false
    }

    private fun updateTouchOverlayVisibility() {
        val overlay = touchOverlay ?: return
        val padVisible = when (touchMode) {
            "on" -> true
            "off" -> false
            else -> !hasPhysicalGamepad() && !gamepadInputSeen
        }
        runOnUiThread {
            if (!padVisible) {
                safeSetTouchState(0, 128, 128, 0)
                overlay.resetState()
            }
            overlay.visibility = if (padVisible) View.VISIBLE else View.GONE
            overlay.setPadEnabled(padVisible)
        }
    }

    override fun getArguments(): Array<String> {
        if (dumpOut != null) {
            return arrayOf(
                "--data", intent?.getStringExtra(EXTRA_DUMP_DATA) ?: filesDir.absolutePath,
                "--renderer", "vulkan", "--internal-scale", "1",
                "--frames", (intent?.getIntExtra(EXTRA_DUMP_FRAMES, 600) ?: 600).toString()
            ) + (if (edition != Edition.DEFAULT) arrayOf("--edition", edition) else emptyArray())
        }
        val renderer = intent?.getStringExtra(EXTRA_RENDERER) ?: "vulkan"
        val internalScale = intent?.getStringExtra(EXTRA_INTERNAL_SCALE) ?: "auto"
        val texFilter = intent?.getStringExtra(EXTRA_TEX_FILTER) ?: "auto"
        val presentFilter = intent?.getStringExtra(EXTRA_PRESENT_FILTER) ?: "sharp"
        val aa = intent?.getStringExtra(EXTRA_AA) ?: "off"
        val texUpscale = intent?.getStringExtra(EXTRA_TEX_UPSCALE) ?: "off"
        val highFps = intent?.getStringExtra(EXTRA_HIGH_FPS) ?: "auto"
        val highFpsEffects = intent?.getStringExtra(EXTRA_HIGH_FPS_EFFECTS) ?: "on"
        val confirm = intent?.getStringExtra(EXTRA_CONFIRM) ?: "auto"
        val fever = intent?.getStringExtra(EXTRA_FEVER) ?: "respect"
        val speed = intent?.getStringExtra(EXTRA_SPEED) ?: "respect"
        val score = intent?.getStringExtra(EXTRA_SCORE) ?: "respect"
        val buttons = intent?.getStringExtra(EXTRA_BUTTONS) ?: "auto"
        val triggers2t = intent?.getStringExtra(EXTRA_TRIGGERS_2T) ?: "stick"

        val args = mutableListOf(
            "--data", filesDir.absolutePath,
            "--renderer", renderer,
            "--tex-filter", texFilter,
            "--present-filter", presentFilter,
            "--aa", aa,
            "--tex-upscale", texUpscale,
            "--high-fps", highFps,
            "--high-fps-effects", highFpsEffects,
            "--confirm", confirm,
            "--fever", fever,
            "--speed", speed,
            "--score", score,
            "--buttons", buttons,
            "--triggers-2t", triggers2t,
            "--keysounds", intent?.getStringExtra(EXTRA_KEYSOUNDS) ?: "buttons",
            "--audio-output", intent?.getStringExtra(EXTRA_AUDIO_OUTPUT) ?: "stereo"
        )
        for ((extra, arg) in listOf(EXTRA_AUDIO_OFFSET to "--audio-offset", EXTRA_VIDEO_OFFSET to "--video-offset")) {
            val ms = intent?.getIntExtra(extra, 0) ?: 0
            if (ms != 0) { args.add(arg); args.add(ms.toString()) }
        }
        if (intent?.getBooleanExtra(EXTRA_CALIBRATE, false) == true) args.add("--calibrate")
        Keymap.normalize(intent?.getStringExtra(EXTRA_KEYMAP)).takeIf { it.isNotEmpty() }?.let {
            args.add("--keymap"); args.add(it)
        }
        if (edition != Edition.DEFAULT) {
            args.add("--edition")
            args.add(edition)
        }
        if (internalScale != "auto") {
            args.add("--internal-scale")
            args.add(internalScale)
        }
        if (intent?.getBooleanExtra(EXTRA_VERBOSE, false) == true) {
            args.add("--verbose")
        }
        return args.toTypedArray()
    }
}
