package io.emotionalsense.p3

import android.content.Context
import android.content.Intent
import android.hardware.input.InputManager
import android.os.Bundle
import android.view.InputDevice
import android.view.SurfaceHolder
import android.view.View
import android.view.ViewGroup
import android.widget.RelativeLayout
import org.libsdl.app.SDLActivity
import java.util.Locale

class GameActivity : SDLActivity(), InputManager.InputDeviceListener {

    companion object {
        const val EXTRA_RENDERER = "renderer"
        const val EXTRA_EDITION = "edition"        // the edition to run (its library in the module package); kr100 when absent
        const val EXTRA_INTERNAL_SCALE = "internal_scale"
        const val EXTRA_TEX_FILTER = "tex_filter"
        const val EXTRA_PRESENT_FILTER = "present_filter"
        const val EXTRA_AA = "aa"
        const val EXTRA_TEX_UPSCALE = "tex_upscale"
        const val EXTRA_HIGH_FPS = "high_fps"
        const val EXTRA_HIGH_FPS_EFFECTS = "high_fps_effects"
        const val EXTRA_HIGH_FPS_RATE = "high_fps_rate"   // a test aid (adb am start --es high_fps_rate 120): pretend the screen has this rate
        const val EXTRA_BGA_SMOOTH = "bga_smooth"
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
        const val EXTRA_AUDIO_OFFSET = "audio_offset"
        const val EXTRA_VIDEO_OFFSET = "video_offset"
        const val EXTRA_VERBOSE = "verbose"
        const val EXTRA_PERF = "perf"
        const val EXTRA_AUDIO_DRIVER = "audio_driver"
        const val EXTRA_MIN_DELAY = "min_delay"
        const val EXTRA_TOUCH_MODE = "touch_mode"

        // Texture dump of the AI pack (TexPack.kt): the game runs one scripted route headless on a scratch data
        // folder (a copy of the save, the disc and module linked), writes the textures it draws to EXTRA_DUMP_OUT,
        // and the process ends. Not a way to play.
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

        private fun safeHostDialogTap(x: Float, y: Float) {
            try {
                nativeHostDialogTap(x, y)
            } catch (_: UnsatisfiedLinkError) {
            }
        }

        private fun safeGetTouchContext(): Int = try {
            nativeGetTouchContext()
        } catch (_: UnsatisfiedLinkError) {
            -1   // the game module is older than this app, or not loaded yet
        }

        private fun safeSetTouchState(buttons: Int, lx: Int, ly: Int, triggers: Int) {
            try {
                nativeSetTouchState(buttons, lx, ly, triggers)
            } catch (_: UnsatisfiedLinkError) {
            }
        }
    }

    private val edition: String get() = intent?.getStringExtra(EXTRA_EDITION)?.takeIf { Edition.get(it) != null } ?: Edition.DEFAULT

    private val dumpOut: String? get() = intent?.getStringExtra(EXTRA_DUMP_OUT)

    private var touchOverlay: TouchControlsOverlay? = null
    private var touchMode: String = "auto"
    private var inputManager: InputManager? = null

    override fun getLibraries(): Array<String> {
        return arrayOf("SDL2", "avutil", "avcodec")
    }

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
        if (!mBrokenLibraries) {
            applyLaunchEnvironment()
            if (dumpOut != null) window.addFlags(android.view.WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)

            if (mLayout != null && dumpOut == null) {
                val overlay = TouchControlsOverlay(this).apply {
                    onStateChanged = { buttons, lx, ly, triggers ->
                        safeSetTouchState(buttons, lx, ly, triggers)
                    }
                    contextProvider = { safeGetTouchContext() }
                    onHostDialogTap = { x, y -> safeHostDialogTap(x, y) }
                    onSettingsClicked = {
                        openLauncherSettings()
                    }
                }
                touchOverlay = overlay
                mLayout.addView(
                    overlay,
                    RelativeLayout.LayoutParams(
                        ViewGroup.LayoutParams.MATCH_PARENT,
                        ViewGroup.LayoutParams.MATCH_PARENT
                    )
                )
            }

            // The SDL surface below the overlay: log its life and have the overlay redrawn when it changes
            // (round 38d, D4). Added next to SDL's own callback, which stays untouched.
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

    private fun applyDumpEnvironment(out: String) {
        val data = java.io.File(filesDir, "textures-disabled").absolutePath         // dump the originals, never a pack
        mapOf(
            "EMOTIONALSENSE_CONFIRM" to "circle", "EMOTIONALSENSE_POLL" to "scene", "EMOTIONALSENSE_CLOCK" to "virtual",
            "EMOTIONALSENSE_TEX_PACK" to data, "EMOTIONALSENSE_CRASH" to "0",
            "SDL_AUDIODRIVER" to "dummy", "SDL_VIDEODRIVER" to "dummy",
            "EMOTIONALSENSE_TEX_DUMP" to out,
            "EMOTIONALSENSE_SCRIPT" to "@" + (intent?.getStringExtra(EXTRA_DUMP_SCRIPT) ?: ""),
            "EMOTIONALSENSE_POKE" to (intent?.getStringExtra(EXTRA_DUMP_POKE) ?: "")
        ).forEach { (k, v) -> nativeSetenv(k, v) }
        // Experiments (adb): extra environment for a dump route, "K=V;K=V".
        intent?.getStringExtra(EXTRA_DUMP_ENV)?.split(';')?.forEach { kv ->
            val i = kv.indexOf('='); if (i > 0) nativeSetenv(kv.substring(0, i), kv.substring(i + 1))
        }
    }

    private fun applyLaunchEnvironment() {
        dumpOut?.let { applyDumpEnvironment(it); return }
        val internalScale = intent?.getStringExtra(EXTRA_INTERNAL_SCALE) ?: "auto"
        nativeSetenv("EMOTIONALSENSE_INTERNAL_SCALE", internalScale)

        intent?.getStringExtra(EXTRA_HIGH_FPS_RATE)?.let { nativeSetenv("EMOTIONALSENSE_HIGH_FPS_RATE", it) }

        // A texture pack copied into files/textures: the game queues the textures it uses that the pack lacks,
        // so the pack can be completed on a PC (copy files/texqueue, run `--build-textures`, copy the new files back).
        if (java.io.File(filesDir, "textures").isDirectory) {
            val queue = java.io.File(filesDir, "texqueue")
            queue.mkdirs()
            nativeSetenv("EMOTIONALSENSE_TEX_QUEUE", queue.absolutePath)
            // one pack for every edition: the game's own folder is editions/<key>, so name the shared one
            nativeSetenv("EMOTIONALSENSE_TEX_PACK", java.io.File(filesDir, "textures").absolutePath)
        }

        val bgaSmooth = intent?.getStringExtra(EXTRA_BGA_SMOOTH) ?: "0"
        nativeSetenv("EMOTIONALSENSE_BGA_SMOOTH", bgaSmooth)
        nativeSetenv("EMOTIONALSENSE_LAUNCHER_BACK", "1")     // the options dialog gets "Open the launcher"

        val subpixel = intent?.getBooleanExtra(EXTRA_SUBPIXEL, true) ?: true
        nativeSetenv("EMOTIONALSENSE_SUBPIXEL", if (subpixel) "1" else "0")

        val unlock = intent?.getBooleanExtra(EXTRA_UNLOCK, true) ?: true
        nativeSetenv("EMOTIONALSENSE_UNLOCK", if (unlock) "1" else "0")

        val unlockItems = intent?.getBooleanExtra(EXTRA_UNLOCK_ITEMS, true) ?: true
        nativeSetenv("EMOTIONALSENSE_UNLOCK_ITEMS", if (unlockItems) "1" else "0")

        val latencyMs = (intent?.getIntExtra(EXTRA_AUDIO_LATENCY_MS, 70) ?: 70).coerceIn(10, 500)
        nativeSetenv("EMOTIONALSENSE_AUDIO_LATENCY_MS", latencyMs.toString())

        if (intent?.getBooleanExtra(EXTRA_VERBOSE, false) == true) {
            nativeSetenv("EMOTIONALSENSE_LOG", "1")
        }
        // SDL audio driver ("auto" leaves SDL's own order: OpenSL ES first, then AAudio).
        val audioDriver = intent?.getStringExtra(EXTRA_AUDIO_DRIVER) ?: "auto"
        if (audioDriver == "aaudio" || audioDriver == "openslES") {
            nativeSetenv("SDL_AUDIODRIVER", audioDriver)
        }
        // Performance log: <files>/logs/perf.log and logcat (tag EmotionalSense).
        if (intent?.getBooleanExtra(EXTRA_PERF, false) == true) {
            nativeSetenv("EMOTIONALSENSE_PERF", "1")
        }
        // Experimental "fewer wakeups": guest delays shorter than this really last this long, and the
        // host loop that runs the game hooks ticks at the same pace (docs/diagnostics.md).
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

        // Diagnostics: extra KEY=VALUE lines from <files>/es_env.txt (app-private; written only
        // through `adb shell run-as` on a debuggable build). Applied last, so they win.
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

    /** Called from the game (JNI): the options dialog's "Open the launcher". */
    @Suppress("unused")
    fun openLauncherFromGame() {
        runOnUiThread { openLauncherSettings() }
    }

    /** Called from the game (JNI): the options dialog's "Restart the game". The process ends right after (host.c), so the
     *  same activity, with the same extras, starts again in a new one. */
    @Suppress("unused")
    fun restartFromGame() {
        runOnUiThread {
            touchOverlay?.resetState()
            safeSetTouchState(0, 128, 128, 0)
            startActivity(Intent(this, GameActivity::class.java).putExtras(intent)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK))
            finish()
        }
    }

    private fun openLauncherSettings() {
        touchOverlay?.resetState()
        safeSetTouchState(0, 128, 128, 0)
        val settingsIntent = Intent(this, LauncherActivity::class.java).apply {
            putExtra(LauncherActivity.EXTRA_OPEN_SETTINGS, true)
            addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP)
        }
        startActivity(settingsIntent)
        finish()
    }

    override fun onResume() {
        super.onResume()
        touchOverlay?.redraw("resume")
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
        touchOverlay?.resetState()
        safeSetTouchState(0, 128, 128, 0)
        super.onPause()
    }

    override fun onDestroy() {
        inputManager?.unregisterInputDeviceListener(this)
        inputManager = null
        super.onDestroy()
        // A dump route ended (the game ran its frames and exited, or it was cancelled): say so, and end this
        // process so that the next route starts the game from nothing.
        dumpOut?.let {
            java.io.File(it, DUMP_FINISHED).writeText("ok\n")
            android.os.Process.killProcess(android.os.Process.myPid())
        }
    }

    override fun onInputDeviceAdded(deviceId: Int) {
        updateTouchOverlayVisibility()
    }

    override fun onInputDeviceRemoved(deviceId: Int) {
        updateTouchOverlayVisibility()
    }

    override fun onInputDeviceChanged(deviceId: Int) {
        updateTouchOverlayVisibility()
    }

    private fun hasPhysicalGamepad(): Boolean {
        for (id in InputDevice.getDeviceIds()) {
            val dev = InputDevice.getDevice(id) ?: continue
            if (dev.isVirtual) continue
            val src = dev.sources
            val isGamepad = (src and InputDevice.SOURCE_GAMEPAD) == InputDevice.SOURCE_GAMEPAD
            val isJoystick = (src and InputDevice.SOURCE_JOYSTICK) == InputDevice.SOURCE_JOYSTICK
            if (isGamepad || isJoystick) {
                return true
            }
        }
        return false
    }

    private fun updateTouchOverlayVisibility() {
        val overlay = touchOverlay ?: return
        val padVisible = when (touchMode) {
            "on" -> true
            "off" -> false
            else -> !hasPhysicalGamepad()
        }
        runOnUiThread {
            if (!padVisible) {
                safeSetTouchState(0, 128, 128, 0)
            }
            overlay.visibility = View.VISIBLE
            overlay.setPadEnabled(padVisible)
        }
    }

    override fun getArguments(): Array<String> {
        if (dumpOut != null) {
            return arrayOf("--data", intent?.getStringExtra(EXTRA_DUMP_DATA) ?: filesDir.absolutePath,
                "--renderer", "vulkan", "--internal-scale", "1",
                "--frames", (intent?.getIntExtra(EXTRA_DUMP_FRAMES, 600) ?: 600).toString()) +
                (if (edition != Edition.DEFAULT) arrayOf("--edition", edition) else emptyArray())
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
            "--data", filesDir.absolutePath,   // the host resolves editions/<key> itself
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
            "--triggers-2t", triggers2t
        )
        for ((extra, arg) in listOf(EXTRA_AUDIO_OFFSET to "--audio-offset", EXTRA_VIDEO_OFFSET to "--video-offset")) {
            val ms = intent?.getIntExtra(extra, 0) ?: 0
            if (ms != 0) { args.add(arg); args.add(ms.toString()) }
        }
        Keymap.normalize(intent?.getStringExtra(EXTRA_KEYMAP)).takeIf { it.isNotEmpty() }?.let { args.add("--keymap"); args.add(it) }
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
