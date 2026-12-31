package io.emotionalsense.p3

import android.Manifest
import android.app.ActivityManager
import android.content.ClipData
import android.content.Intent
import android.content.SharedPreferences
import android.content.pm.ActivityInfo
import android.content.pm.PackageManager
import android.graphics.Color
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.provider.OpenableColumns
import android.provider.Settings
import android.view.KeyEvent
import android.view.WindowManager
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.OnBackPressedCallback
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import org.json.JSONObject
import java.io.File

class LauncherActivity : ComponentActivity(), PrepareJob.Listener {

    companion object {
        const val EXTRA_OPEN_SETTINGS = "open_settings"
        const val EXTRA_RELAUNCH_EDITION = "relaunch_edition"
        const val EXTRA_SKIP_OPENING = "skip_opening"
        const val RELAUNCH_ALIAS = "io.emotionalsense.p3.Relaunch"
        const val PREFS_NAME = "es_prefs"

        private const val REQ_PICK_ISO = 1001
        private const val REQ_INSTALL_PERM = 1002
        private const val REQ_NOTIF_PERM = 1003
        private const val REQ_PICK_UPDATE = 1004
        private const val REQ_PICK_SAVE = 1005
        private const val STATE_ISO_URI = "iso_uri"
        private const val STATE_ISO_NAME = "iso_name"
        private const val TEXPACK_AUTO_DEFAULT = true

        private val RENDERER_VALUES = listOf("vulkan", "software")
        private val SCALE_VALUES = listOf("auto", "1", "2", "3", "4")
        private val AUDIO_OUTPUT_VALUES = listOf("stereo", "mono")
        private val KEYSOUNDS_VALUES = listOf("buttons", "music")
        private val TEX_FILTER_VALUES = listOf("auto", "linear", "nearest")
        private val PRESENT_VALUES = listOf("sharp", "nearest", "linear")
        private val AA_VALUES = listOf("off", "ssaa2", "ssaa4")
        private val TEX_UPSCALE_VALUES = listOf("off", "lanczos")
        private val HIGH_FPS_VALUES = listOf("auto", "off", "on")
        private val HIGH_FPS_FX_VALUES = listOf("on", "off")
        private val BGA_VALUES = listOf("0", "blend")
        /* the options stepped in ms: preference key to (default, range) */
        private val MS_OPTIONS = mapOf(
            "audio_latency_ms" to (0 to 0..500),    // 0 = Auto
            "audio_offset" to (0 to -200..500),
            "video_offset" to (0 to -200..200),
        )
        private val CONFIRM_VALUES = listOf("auto", "cross", "circle")
        private val RESPECT_ORIG_VALUES = listOf("respect", "original")
        private val BUTTONS_VALUES = listOf("auto", "playstation", "xbox", "steamdeck", "switch", "keyboard")
        private val TRIGGERS_VALUES = listOf("stick", "lr")
        private val TOUCH_MODE_VALUES = listOf("auto", "on", "off")
        private val TOUCH_LAYOUT_VALUES = listOf("adaptive", "classic")
        private val TOUCH_HAPTICS_VALUES = listOf("off", "low", "medium", "high")
        private val AUDIO_DRIVER_VALUES = listOf("auto", "aaudio", "openslES")
        private val APP_UPDATE_VALUES = listOf("on", "off")
    }

    enum class Screen { SETUP, LOADING, PLAY, OPTIONS }

    private lateinit var assets: P3Assets
    private val mainHandler = Handler(Looper.getMainLooper())
    private var edition: String = Edition.DEFAULT
    private var screen: Screen = Screen.SETUP
    private var setupBack = false
    private var optionsTab = 0
    private var selectedIso: IsoExtractor.IsoSourceSpec? = null
    private var selectedIsoEdition: String? = null
    private var pendingUpdate: Uri? = null
    private var pendingInstallAfterPerm = false
    private var pendingAppUpdate = false
    private var autoLaunchConsumed = false
    private var gameLaunched = false
    private var switchingGame = false
    private var logExpanded = false
    private val logLines = ArrayList<String>()
    private var progressFrac = 0f
    private var progressLabel = ""
    private var bannerText = ""

    // Dialog states
    private var showTexInvite = false
    private var showCalibInvite = false
    private var appUpdateInfo: AppUpdate.Info? = null
    private var appUpdateDownloading = false
    private var appUpdateProgress = 0f
    @Volatile private var appUpdateCancel = false
    private var showKeymapDialog = false
    private var keymapCapture: Pair<String, String>? = null
    private var keymapMessage = ""

    private val backCallback = object : OnBackPressedCallback(false) {
        override fun handleOnBackPressed() {
            handleBack()
        }
    }

    private lateinit var uiState: P3UiState
    private var composeState by mutableStateOf<P3UiState?>(null)

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge(
            statusBarStyle = SystemBarStyle.dark(Color.TRANSPARENT),
            navigationBarStyle = SystemBarStyle.dark(Color.TRANSPARENT),
        )
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            window.isNavigationBarContrastEnforced = false
        }

        assets = P3Assets(this)
        val prefs = getSharedPreferences(PREFS_NAME, MODE_PRIVATE)
        if (!prefs.contains("touch_layout")) {
            val migrated = TouchTable.migrateLegacyTouchLayout(this)
            prefs.edit().putString("touch_layout", migrated).apply()
        }
        migrateHighFps(prefs)
        edition = prefs.getString("edition", Edition.DEFAULT) ?: Edition.DEFAULT
        onBackPressedDispatcher.addCallback(this, backCallback)

        val history = PrepareJob.attach(this)
        logLines.addAll(history)
        if (PrepareJob.busy) {
            screen = Screen.LOADING
            progressFrac = PrepareJob.progressFrac
            progressLabel = PrepareJob.progressLabel
        }

        restoreSelectedIso(savedInstanceState)
        if (selectedIso == null) detectLocalIso()

        val initialSnap = ModuleState.evaluate(this, edition)
        if (!PrepareJob.busy) {
            screen = if (intent?.getBooleanExtra(EXTRA_OPEN_SETTINGS, false) == true) {
                Screen.OPTIONS
            } else if (initialSnap.readiness == ReadinessState.READY || initialSnap.discReady || initialSnap.preparedSoExists) {
                Screen.PLAY
            } else {
                Screen.SETUP
            }
        }

        syncUiState()

        setContent {
            val st = composeState ?: return@setContent
            P3LauncherScreen(
                state = st,
                assets = assets,
                onSelectEdition = { key ->
                    edition = key
                    savePref { putString("edition", key) }
                    syncUiState()
                },
                onPlay = { launchGame() },
                onCalibrate = { launchGame(calibrate = true) },
                onInstall = { startInstallModule() },
                onPrepare = { startPrepare() },
                onPickIso = { pickIso() },
                onPickUpdate = { pickUpdate() },
                onOpenOptions = { screen = Screen.OPTIONS; optionsTab = 0; syncUiState() },
                onOpenSetup = { screen = Screen.SETUP; setupBack = true; syncUiState() },
                onCancelJob = {
                    PrepareJob.cancelRequested.set(true)
                    appendLog(Txt.s(R.string.log_cancel_req))
                },
                onBack = { handleBack() },
                onSelectTab = { idx -> optionsTab = idx.coerceIn(0, 5); syncUiState() },
                onSetString = { k, v -> savePref { putString(k, v) }; syncUiState() },
                onSetBool = { k, v -> savePref { putBoolean(k, v) }; syncUiState() },
                onStepMs = { key, delta ->
                    val old = msPref(key)
                    // To the next multiple of 5: a calibrated 57 goes to 55, so the arrows can reach 0.
                    val next = if (delta > 0) Math.floorDiv(old, 5) * 5 + 5 else Math.floorDiv(old - 1, 5) * 5
                    var new = next.coerceIn(MS_OPTIONS.getValue(key).second)
                    // The latency goes Auto (0), 10, 15, ...: nothing between Auto and 10 ms.
                    if (key == "audio_latency_ms" && new in 1..9) new = if (delta > 0) 10 else 0
                    savePref { putInt(key, new) }
                    syncUiState()
                },
                onTexBuild = { onTexBuildClicked() },
                onTexRemove = { removeTexPack() },
                onTouchPosition = { startActivity(Intent(this, TouchPositionActivity::class.java)) },
                onOpenKeymap = { showKeymapDialog = true; syncUiState() },
                onKeymapPick = { act, lbl -> keymapCapture = act to lbl; keymapMessage = ""; syncUiState() },
                onKeymapRestore = { savePref { putString("kbmap", "") }; syncUiState() },
                onKeymapDismiss = { showKeymapDialog = false; keymapCapture = null; syncUiState() },
                onKeymapCancelCapture = { keymapCapture = null; keymapMessage = ""; syncUiState() },
                onRestoreDefaults = { restoreDefaults() },
                onExportPerf = { exportPerfLogs() },
                onImportSave = { pickSave() },
                onToggleLog = { logExpanded = !logExpanded; syncUiState() },
                onTexInviteAccept = {
                    showTexInvite = false
                    screen = Screen.OPTIONS
                    optionsTab = 2
                    syncUiState()
                    onTexBuildClicked()
                },
                onTexInviteLater = {
                    showTexInvite = false
                    screen = Screen.OPTIONS
                    optionsTab = 2
                    maybeInviteCalib(ModuleState.evaluate(this, edition).readiness == ReadinessState.READY)
                    syncUiState()
                },
                onCalibInviteAccept = { dismissCalibInvite(); launchGame(calibrate = true) },
                onCalibInviteLater = { dismissCalibInvite() },
                onAppUpdateAccept = { appUpdateInfo?.let { startAppUpdate(it) } },
                onAppUpdateLater = { appUpdateInfo = null; syncUiState() },
                onAppUpdateSkip = {
                    appUpdateInfo?.let { AppUpdate.skip(this, it.version) }
                    appUpdateInfo = null
                    syncUiState()
                },
                onAppUpdateCancel = { appUpdateCancel = true },
            )
        }

        if (!PrepareJob.busy && !File(filesDir, "kit/kit_manifest.json").isFile) {
            initKitInBackground()
        }

        handleRelaunchIntent(intent)

        AppUpdate.checkAsync(this) { info ->
            runOnUiThread {
                if (!AppUpdate.announcedThisRun && AppUpdate.announce(this)) {
                    AppUpdate.announcedThisRun = true
                    appUpdateInfo = info
                    syncUiState()
                }
            }
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        if (intent.getBooleanExtra(EXTRA_OPEN_SETTINGS, false)) {
            screen = Screen.OPTIONS
            syncUiState()
        }
        handleRelaunchIntent(intent)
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

    private fun handleRelaunchIntent(inIntent: Intent?) {
        if (inIntent?.component?.className != RELAUNCH_ALIAS) return
        val targetEd = inIntent.getStringExtra(EXTRA_RELAUNCH_EDITION)?.takeIf { Edition.get(it) != null } ?: return
        inIntent.removeExtra(EXTRA_RELAUNCH_EDITION)
        switchingGame = true
        requestedOrientation = ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE
        disableTransition(open = true)
        edition = targetEd
        savePref { putString("edition", targetEd) }
        screen = Screen.PLAY
        syncUiState()
        mainHandler.postDelayed({
            switchingGame = false
            requestedOrientation = ActivityInfo.SCREEN_ORIENTATION_UNSPECIFIED
            syncUiState()
        }, 3500L)
        mainHandler.postDelayed({ launchWhenGameExited(triesLeft = 25) }, 120L)
    }

    private fun isGameProcessRunning(): Boolean {
        val am = getSystemService(ACTIVITY_SERVICE) as? ActivityManager ?: return false
        val target = "$packageName:game"
        @Suppress("DEPRECATION")
        return am.runningAppProcesses?.any { it.processName == target } == true
    }

    private fun launchWhenGameExited(triesLeft: Int) {
        if (isFinishing || isDestroyed) return
        if (triesLeft > 0 && isGameProcessRunning()) {
            mainHandler.postDelayed({ launchWhenGameExited(triesLeft - 1) }, 60L)
            return
        }
        launchGame()
    }

    override fun onResume() {
        super.onResume()
        if (pendingAppUpdate && Build.VERSION.SDK_INT >= 26 && packageManager.canRequestPackageInstalls()) {
            pendingAppUpdate = false
            AppUpdate.pending(this)?.let { startAppUpdate(it) }
        }
        if (pendingInstallAfterPerm && Build.VERSION.SDK_INT >= 26 && packageManager.canRequestPackageInstalls()) {
            pendingInstallAfterPerm = false
            startInstallModule()
            return
        }
        applyGameOptionChanges()
        val snap = ModuleState.evaluate(this, edition)
        val prefs = getSharedPreferences(PREFS_NAME, MODE_PRIVATE)
        if (!PrepareJob.busy && screen == Screen.LOADING) {
            screen = if (snap.readiness == ReadinessState.READY || snap.discReady) Screen.PLAY else Screen.SETUP
        }
        maybeInviteTexPack(snap.readiness == ReadinessState.READY, TexPack.available(this), TexPack.isBuilt(this))
        maybeInviteCalib(snap.readiness == ReadinessState.READY)
        syncUiState()

        if (gameLaunched) {
            gameLaunched = false
            autoUpscaleQueue()
        } else if (!autoLaunchConsumed && !switchingGame &&
            intent?.getBooleanExtra(EXTRA_OPEN_SETTINGS, false) != true &&
            prefs.getBoolean("auto_launch", true) &&
            snap.readiness == ReadinessState.READY &&
            !PrepareJob.busy &&
            appUpdateInfo == null &&
            !showTexInvite &&
            !showCalibInvite
        ) {
            autoLaunchConsumed = true
            launchGame()
        }
    }

    override fun onStop() {
        super.onStop()
        if (switchingGame) {
            switchingGame = false
            requestedOrientation = ActivityInfo.SCREEN_ORIENTATION_UNSPECIFIED
            syncUiState()
        }
    }

    override fun onDestroy() {
        PrepareJob.detach(this)
        super.onDestroy()
    }

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        (selectedIso as? IsoExtractor.IsoSourceSpec.ContentUri)?.let {
            outState.putParcelable(STATE_ISO_URI, it.uri)
            outState.putString(STATE_ISO_NAME, it.displayName)
        }
    }

    private fun restoreSelectedIso(state: Bundle?) {
        @Suppress("DEPRECATION")
        val uri = state?.getParcelable<Uri>(STATE_ISO_URI) ?: return
        val name = state.getString(STATE_ISO_NAME) ?: "disc.iso"
        selectedIso = IsoExtractor.IsoSourceSpec.ContentUri(uri, name)
        identifyIso()
    }

    // ---- PrepareJob.Listener ----

    override fun onLog(line: String) {
        logLines.add(line)
        if (logLines.size > 400) logLines.removeAt(0)
        if (screen == Screen.LOADING || logExpanded) syncUiState()
    }

    override fun onProgress(frac: Float, label: String) {
        progressFrac = frac
        progressLabel = label
        if (screen == Screen.LOADING) syncUiState()
    }

    override fun onFinished() {
        val snap = ModuleState.evaluate(this, edition)
        screen = if (snap.readiness == ReadinessState.READY || snap.discReady || snap.preparedSoExists) Screen.PLAY else Screen.SETUP
        maybeInviteTexPack(snap.readiness == ReadinessState.READY, TexPack.available(this), TexPack.isBuilt(this))
        maybeInviteCalib(snap.readiness == ReadinessState.READY)
        syncUiState()
    }

    // ---- Key handling (including Keymap capture) ----

    override fun dispatchKeyEvent(ev: KeyEvent): Boolean {
        val cap = keymapCapture
        if (cap != null && ev.action == KeyEvent.ACTION_DOWN) {
            if (ev.keyCode == KeyEvent.KEYCODE_ESCAPE || ev.keyCode == KeyEvent.KEYCODE_BACK) {
                keymapCapture = null
                keymapMessage = ""
                syncUiState()
                return true
            }
            val keyName = Keymap.nameOf(ev.keyCode)
            if (keyName == null) {
                keymapMessage = Txt.s(R.string.km_bad, ev.keyCode.toString())
                syncUiState()
                return true
            }
            val prefs = getSharedPreferences(PREFS_NAME, MODE_PRIVATE)
            val current = Keymap.parse(prefs.getString("kbmap", "") ?: "")
            if (!Keymap.set(current, cap.first, keyName)) {
                keymapMessage = Txt.s(R.string.km_bad, keyName)
                syncUiState()
                return true
            }
            savePref { putString("kbmap", Keymap.serialize(current)) }
            keymapCapture = null
            keymapMessage = ""
            syncUiState()
            return true
        }
        if (ev.action == KeyEvent.ACTION_DOWN && ev.repeatCount == 0) {
            when (ev.keyCode) {
                KeyEvent.KEYCODE_Q, KeyEvent.KEYCODE_BUTTON_L1 -> if (screen == Screen.OPTIONS) {
                    optionsTab = (optionsTab + 5) % 6; syncUiState(); return true
                }
                KeyEvent.KEYCODE_E, KeyEvent.KEYCODE_BUTTON_R1 -> if (screen == Screen.OPTIONS) {
                    optionsTab = (optionsTab + 1) % 6; syncUiState(); return true
                }
            }
        }
        return super.dispatchKeyEvent(ev)
    }

    private fun handleBack() {
        when {
            keymapCapture != null -> { keymapCapture = null; syncUiState() }
            showKeymapDialog -> { showKeymapDialog = false; syncUiState() }
            PrepareJob.busy && screen == Screen.LOADING -> {
                PrepareJob.cancelRequested.set(true)
                appendLog(Txt.s(R.string.log_cancel_req))
            }
            screen == Screen.OPTIONS -> { screen = Screen.PLAY; syncUiState() }
            screen == Screen.SETUP && setupBack -> { setupBack = false; screen = Screen.PLAY; syncUiState() }
            else -> finish()
        }
    }

    // ---- Preferences & State Sync ----

    private fun savePref(block: SharedPreferences.Editor.() -> Unit) {
        getSharedPreferences(PREFS_NAME, MODE_PRIVATE).edit().apply(block).apply()
    }

    private fun restoreDefaults() {
        val prompted = getSharedPreferences(PREFS_NAME, MODE_PRIVATE).getBoolean("calib_prompted", false)
        savePref { clear().putBoolean("calib_prompted", prompted).putBoolean("high_fps_migrated", true) }   // state, not options
        appendLog(Txt.s(R.string.log_defaults_restored))
        syncUiState()
    }

    private fun msPref(key: String): Int {
        val (def, range) = MS_OPTIONS.getValue(key)
        return getSharedPreferences(PREFS_NAME, MODE_PRIVATE).getInt(key, def).coerceIn(range)
    }

    /** 0.6.0, once: an "off" of high_fps goes back to the default, so that updating shows the smoother notes. */
    private fun migrateHighFps(prefs: SharedPreferences) {
        val f = File(filesDir, "launcher.json")     // the game's dialog writes it, and it is imported into the prefs
        try {
            val j = JSONObject(f.readText())
            if (!j.has("high_fps_migrated")) {
                if (j.optString("high_fps") == "off") j.remove("high_fps")
                f.writeText(j.put("high_fps_migrated", true).toString(1))
            }
        } catch (_: Exception) {}                   // no file: nothing to migrate there
        if (prefs.getBoolean("high_fps_migrated", false)) return
        savePref {
            if (prefs.getString("high_fps", null) == "off") remove("high_fps")
            putBoolean("high_fps_migrated", true)
        }
    }

    private fun applyGameOptionChanges() {
        val f = File(filesDir, "launcher.json")
        if (!f.isFile) return
        try {
            val j = JSONObject(f.readText())
            val map = mapOf(
                "button_style" to Pair("buttons", BUTTONS_VALUES),
                "triggers_2t" to Pair("triggers_2t", TRIGGERS_VALUES),
                "fever" to Pair("fever", RESPECT_ORIG_VALUES),
                "score" to Pair("score", RESPECT_ORIG_VALUES),
                "speed" to Pair("speed", RESPECT_ORIG_VALUES),
                "confirm" to Pair("confirm", CONFIRM_VALUES),
                "scale" to Pair("internal_scale", SCALE_VALUES),
                "present_filter" to Pair("present_filter", PRESENT_VALUES),
                "aa" to Pair("aa", AA_VALUES),
                "high_fps" to Pair("high_fps", HIGH_FPS_VALUES),
                "high_fps_effects" to Pair("high_fps_effects", HIGH_FPS_FX_VALUES),
                "video_upscale" to Pair("video_upscale", listOf("on", "off")),
                "bga_smooth" to Pair("bga_smooth", BGA_VALUES),
                "renderer" to Pair("renderer", RENDERER_VALUES),
                "tex_upscale" to Pair("tex_upscale", TEX_UPSCALE_VALUES),
                "audio_output" to Pair("audio_output", AUDIO_OUTPUT_VALUES),
                "keysounds" to Pair("keysounds", KEYSOUNDS_VALUES),
                "app_update_check" to Pair("app_update_check", APP_UPDATE_VALUES),
            )
            savePref {
                for ((k, pv) in map) {
                    val v = j.optString(k, "")
                    if (v in pv.second) putString(pv.first, v)
                }
                for (k in listOf("unlock", "unlock_items")) {
                    if (j.has(k) && j.opt(k) is Boolean) putBoolean(k, j.getBoolean(k))
                }
                j.optString("texpack_auto", "").let {
                    if (it == "on" || it == "off") putBoolean("texpack_auto", it == "on")
                }
                for (k in listOf("audio_offset", "video_offset")) {
                    j.optString(k, "").toIntOrNull()?.takeIf { it in MS_OPTIONS.getValue(k).second }?.let { putInt(k, it) }
                }
                // the game writes one "kb_<action>" per action (and "kbmap": ""); the prefs keep the one text
                if (j.has("kbmap")) {
                    val spec = StringBuilder(j.optString("kbmap", ""))
                    for (a in Keymap.ACTIONS) if (j.has("kb_$a")) spec.append(",$a=").append(j.optString("kb_$a").ifEmpty { "none" })
                    putString("kbmap", Keymap.normalize(spec.toString()))
                }
            }
            // the controller map has no screen here: the game reads it from this file, so it stays
            val pad = JSONObject()
            for (k in j.keys()) if (k.startsWith("pad")) pad.put(k, j.get(k))
            if (pad.length() > 0) {
                f.writeText(pad.toString())
                return
            }
        } catch (_: Exception) {
        }
        f.delete()
    }

    private fun computeDrawWarn(scale: String, aa: String): String {
        val s = scale.toIntOrNull() ?: return ""
        val mult = when (aa) { "ssaa2" -> 2; "ssaa4" -> 4; else -> 1 }
        val total = s * mult
        return if (total > 2) Txt.s(R.string.draw_warn, total) else ""
    }

    private fun keymapDisplayList(prefs: SharedPreferences): List<Pair<String, String>> {
        val map = Keymap.parse(prefs.getString("kbmap", "") ?: "")
        // Track 1 to 6 as DJMAX RESPECT numbers them, then the rest (es_keymap.SHOWN; no Down, no SELECT)
        val shown = listOf("left", "up", "right", "square", "triangle", "circle", "cross", "l", "r", "start",
                           "stick_left", "stick_right", "trigger_left", "trigger_right")
        val names = mapOf("left" to "Track 1", "up" to "Track 2", "right" to "Track 3", "square" to "Track 4",
                          "triangle" to "Track 5", "circle" to "Track 6", "cross" to "Fever", "l" to "Speed Down", "r" to "Speed Up")
        return shown.map { act ->
            val label = when (act) {
                "stick_left" -> Txt.s(R.string.km_stick_left)
                "stick_right" -> Txt.s(R.string.km_stick_right)
                "trigger_left" -> Txt.s(R.string.km_trigger_left)
                "trigger_right" -> Txt.s(R.string.km_trigger_right)
                else -> names[act] ?: act.replaceFirstChar { it.uppercase() }
            }
            val key = map[act] ?: Keymap.DEFAULTS[act] ?: Txt.s(R.string.opt_none)
            act to "$label — $key"
        }
    }

    private fun syncUiState() {
        val prefs = getSharedPreferences(PREFS_NAME, MODE_PRIVATE)
        val snap = ModuleState.evaluate(this, edition)
        val available = Edition.ALL.filter {
            it.key == edition || ModuleState.sourceReady(this, it.key) || ModuleState.evaluate(this, it.key).readiness == ReadinessState.READY
        }.map { it.key }
        val shortStamp = ModuleState.shortStamp(BuildConfig.KIT_VERSION_STAMP)

        val isoSpec = selectedIso
        val (isoText, isoOk) = when {
            isoSpec is IsoExtractor.IsoSourceSpec.LocalFile ->
                Txt.s(R.string.iso_auto, isoSpec.file.name, (isoSpec.file.length() / (1024 * 1024)).toInt()) to true
            isoSpec is IsoExtractor.IsoSourceSpec.ContentUri ->
                Txt.s(R.string.iso_saf, isoSpec.displayName) to true
            snap.discReady ->
                Txt.s(R.string.iso_extracted, Edition.label(edition)) to true
            else ->
                Txt.s(R.string.iso_none) to false
        }

        val banner = when (snap.readiness) {
            ReadinessState.READY -> Txt.s(R.string.ban_ready, shortStamp)
            ReadinessState.NEEDS_INSTALL -> PrepareJob.installError?.let { Txt.s(R.string.ban_install_failed, it) }
                ?: Txt.s(R.string.ban_module_ready, snap.targetVersionCode)
            ReadinessState.NEEDS_REPREPARE_LAUNCHER_UPDATED -> Txt.s(R.string.ban_updated)
            ReadinessState.NEEDS_PREPARE_FIRST -> Txt.s(R.string.ban_extracted)
            ReadinessState.NEEDS_ISO -> Txt.s(R.string.ban_pick)
        }

        val scale = prefs.getString("internal_scale", "auto") ?: "auto"
        val aa = prefs.getString("aa", "off") ?: "off"
        val texAvail = TexPack.available(this)
        val texBuilt = texAvail && TexPack.isBuilt(this)

        val showUpdateBtn = (selectedIsoEdition?.let { Edition.updateOf(it) != null } == true) ||
            UpdateInstaller.preparable(filesDir).isNotEmpty()

        backCallback.isEnabled = keymapCapture != null || showKeymapDialog || PrepareJob.busy ||
            screen == Screen.OPTIONS || (screen == Screen.SETUP && setupBack)

        val state = P3UiState(
            screen = screen,
            edition = edition,
            availableEditions = available,
            snapshot = snap,
            kitStampShort = shortStamp,
            setupBack = setupBack,
            isoStatusText = isoText,
            isoStatusOk = isoOk,
            showPickUpdate = showUpdateBtn,
            canPrepare = selectedIso != null || ModuleState.sourceReady(this, edition) || pendingUpdate != null,
            progressFrac = progressFrac,
            progressLabel = progressLabel,
            lastLog = logLines.lastOrNull() ?: "",
            logLines = logLines.toList(),
            logExpanded = logExpanded,
            busy = PrepareJob.busy,
            bannerText = banner,
            optionsTab = optionsTab,
            renderer = prefs.getString("renderer", "vulkan") ?: "vulkan",
            internalScale = scale,
            texFilter = prefs.getString("tex_filter", "auto") ?: "auto",
            presentFilter = prefs.getString("present_filter", "sharp") ?: "sharp",
            aa = aa,
            texUpscale = prefs.getString("tex_upscale", "off") ?: "off",
            highFps = prefs.getString("high_fps", "auto") ?: "auto",
            highFpsEffects = prefs.getString("high_fps_effects", "on") ?: "on",
            bgaSmooth = prefs.getString("bga_smooth", "0") ?: "0",
            videoUpscale = prefs.getString("video_upscale", "on") ?: "on",
            subpixel = prefs.getBoolean("subpixel", true),
            drawWarn = computeDrawWarn(scale, aa),
            audioDriver = prefs.getString("audio_driver", "auto") ?: "auto",
            audioLatencyMs = msPref("audio_latency_ms"),
            audioOutput = prefs.getString("audio_output", "stereo") ?: "stereo",
            keysounds = prefs.getString("keysounds", "buttons") ?: "buttons",
            audioOffsetMs = msPref("audio_offset"),
            videoOffsetMs = msPref("video_offset"),
            texPackAvail = texAvail,
            texPackBuilt = texBuilt,
            texPackCount = if (texBuilt) TexPack.packCount(this) else 0,
            texPackQueue = if (texBuilt) TexPack.queueCount(this) else 0,
            texPackConvert = if (texBuilt) TexPack.convertCount(this) else 0,
            texPackEstMin = TexPack.estimateMinutes(this),
            texPackAuto = prefs.getBoolean("texpack_auto", TEXPACK_AUTO_DEFAULT),
            buttons = prefs.getString("buttons", "auto") ?: "auto",
            confirm = prefs.getString("confirm", "auto") ?: "auto",
            triggers2t = prefs.getString("triggers_2t", "stick") ?: "stick",
            touchMode = prefs.getString("touch_mode", "auto") ?: "auto",
            touchLayout = prefs.getString("touch_layout", "adaptive") ?: "adaptive",
            touchHaptics = prefs.getString("touch_haptics", "medium") ?: "medium",
            fever = prefs.getString("fever", "respect") ?: "respect",
            speed = prefs.getString("speed", "respect") ?: "respect",
            score = prefs.getString("score", "respect") ?: "respect",
            unlock = prefs.getBoolean("unlock", true),
            unlockItems = prefs.getBoolean("unlock_items", true),
            appUpdateCheck = prefs.getString("app_update_check", "on") ?: "on",
            autoLaunch = prefs.getBoolean("auto_launch", true),
            verbose = prefs.getBoolean("verbose", false),
            perf = prefs.getBoolean("perf", false),
            minDelay = prefs.getBoolean("min_delay", false),
            showTexInvite = showTexInvite,
            showCalibInvite = showCalibInvite,
            appUpdateInfo = appUpdateInfo,
            appUpdateDownloading = appUpdateDownloading,
            appUpdateProgress = appUpdateProgress,
            showKeymapDialog = showKeymapDialog,
            keymapEntries = if (showKeymapDialog) keymapDisplayList(prefs) else emptyList(),
            keymapCapture = keymapCapture,
            keymapMessage = keymapMessage,
            switchingGame = switchingGame,
        )
        uiState = state
        composeState = state
    }

    // ---- Pipeline / ISO / Update / TexPack / AppUpdate ----

    private fun detectLocalIso() {
        val dir = getExternalFilesDir(null) ?: return
        val match = dir.listFiles()?.firstOrNull {
            it.isFile && it.extension.lowercase() in setOf("iso", "cso", "zso")
        }
        if (match != null) {
            selectedIso = IsoExtractor.IsoSourceSpec.LocalFile(match)
            identifyIso()
        }
    }

    private fun initKitInBackground() {
        Thread {
            try {
                RecompPipeline.ensureKitExtracted(this, log = { runOnUiThread { appendLog(it) } })
                runOnUiThread { syncUiState() }
            } catch (t: Throwable) {
                runOnUiThread { appendLog(t.message ?: "kit error") }
            }
        }.start()
    }

    private fun pickIso() {
        val intent = Intent(Intent.ACTION_OPEN_DOCUMENT).apply {
            addCategory(Intent.CATEGORY_OPENABLE)
            type = "*/*"
        }
        @Suppress("DEPRECATION")
        startActivityForResult(intent, REQ_PICK_ISO)
    }

    private fun pickUpdate() {
        Toast.makeText(this, Txt.s(R.string.toast_pick_pboot), Toast.LENGTH_LONG).show()
        @Suppress("DEPRECATION")
        startActivityForResult(Intent(Intent.ACTION_OPEN_DOCUMENT_TREE), REQ_PICK_UPDATE)
    }

    private fun pickSave() {
        if (isGameProcessRunning() || PrepareJob.busy) {      // the game would write over it
            showMessage(Txt.s(R.string.imp_running))
            return
        }
        Toast.makeText(this, Txt.s(R.string.imp_pick), Toast.LENGTH_LONG).show()
        @Suppress("DEPRECATION")
        startActivityForResult(Intent(Intent.ACTION_OPEN_DOCUMENT_TREE), REQ_PICK_SAVE)
    }

    private fun showMessage(text: String) {
        appendLog(text)
        android.app.AlertDialog.Builder(this).setMessage(text).setPositiveButton(android.R.string.ok, null).show()
    }

    private fun importSave(uri: Uri) {
        val key = edition
        val go = {
            Thread {
                val msg = try {
                    val backup = SaveImport.run(this, uri, key)
                    Txt.s(R.string.imp_done) + (backup?.let { "\n" + it.name } ?: "")
                } catch (e: Exception) {
                    e.message ?: Txt.s(R.string.imp_failed, e.javaClass.simpleName)
                }
                runOnUiThread { if (!isDestroyed) { showMessage(msg); syncUiState() } }
            }.start()
        }
        if (!SaveImport.current(filesDir, key).isFile) {
            go()
            return
        }
        android.app.AlertDialog.Builder(this).setMessage(Txt.s(R.string.imp_confirm))
            .setNegativeButton(android.R.string.cancel, null)
            .setPositiveButton(android.R.string.ok) { _, _ -> go() }
            .show()
    }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode == REQ_PICK_ISO && resultCode == RESULT_OK) {
            val uri = data?.data ?: return
            try {
                contentResolver.takePersistableUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION)
            } catch (_: SecurityException) {
            }
            val name = queryDisplayName(uri) ?: uri.lastPathSegment ?: "disc.iso"
            selectedIso = IsoExtractor.IsoSourceSpec.ContentUri(uri, name)
            appendLog("Selected SAF URI: $name") // i18n-ok
            identifyIso()
            syncUiState()
        } else if (requestCode == REQ_PICK_SAVE && resultCode == RESULT_OK) {
            importSave(data?.data ?: return)
        } else if (requestCode == REQ_PICK_UPDATE && resultCode == RESULT_OK) {
            val uri = data?.data ?: return
            val iso = selectedIso
            val isoUpdate = selectedIsoEdition?.let { Edition.updateOf(it) }
            if (iso != null && isoUpdate != null) {
                Thread {
                    val msg = try {
                        val key = UpdateInstaller.peekEdition(this, uri)
                        if (key == isoUpdate.key) { pendingUpdate = uri; Txt.s(R.string.upd_recognized, Edition.label(key)) }
                        else Txt.s(R.string.upd_wrong, key, selectedIsoEdition ?: "")
                    } catch (e: Exception) { e.message ?: Txt.s(R.string.upd_invalid) }
                    runOnUiThread { appendLog(msg); syncUiState() }
                }.start()
                return
            }
            if (UpdateInstaller.preparable(filesDir).isEmpty()) {
                appendLog(Txt.s(R.string.log_pick_disc_first))
                return
            }
            prepareWith(null, uri)
        }
    }

    private fun identifyIso() {
        val iso = selectedIso
        pendingUpdate = null
        selectedIsoEdition = null
        if (iso == null) return
        Thread {
            val key = IsoExtractor.peekEdition(this, iso)
            runOnUiThread {
                if (selectedIso === iso) {
                    selectedIsoEdition = key
                    syncUiState()
                }
            }
        }.start()
    }

    private fun queryDisplayName(uri: Uri): String? {
        contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { c ->
            if (c.moveToFirst()) {
                val idx = c.getColumnIndex(OpenableColumns.DISPLAY_NAME)
                if (idx >= 0) return c.getString(idx)
            }
        }
        return null
    }

    private fun requestNotificationPermission() {
        if (Build.VERSION.SDK_INT >= 33 &&
            checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED
        ) {
            requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), REQ_NOTIF_PERM)
        }
    }

    private fun startPrepare() {
        if (selectedIso == null && !ModuleState.sourceReady(this, edition) && pendingUpdate == null) {
            appendLog(Txt.s(R.string.log_pick_iso_first))
            screen = Screen.SETUP
            syncUiState()
            return
        }
        prepareWith(selectedIso, pendingUpdate)
    }

    private fun prepareWith(iso: IsoExtractor.IsoSourceSpec?, updateTree: Uri?) {
        requestNotificationPermission()
        savePref { putBoolean("tex_invite_pending", true) }
        val current = edition
        val started = PrepareJob.start(this, PrepareJob.Kind.PREPARE) { ctx ->
            // neither one: preparing the current edition again, still one stage (0 would make the progress infinite)
            val n = maxOf(1, (if (iso != null) 1 else 0) + (if (updateTree != null) 1 else 0))
            var stage = 0
            fun run(spec: IsoExtractor.IsoSourceSpec?, ed: String?) {
                val i = stage++
                val so = RecompPipeline.runFullPipeline(
                    context = ctx,
                    isoSpec = spec,
                    edition = ed,
                    force = false,
                    log = { PrepareJob.log(it) },
                    progress = { frac, label -> PrepareJob.progress(ctx, (i + frac) / n, label) },
                    cancelled = { PrepareJob.cancelRequested.get() }
                )
                val built = Edition.ALL.first { RecompPipeline.getBuiltGameSo(ctx, it.key) == so }
                ctx.getSharedPreferences(PREFS_NAME, MODE_PRIVATE).edit().putString("edition", built.key).apply()
                if (built.isUpdate) {
                    UpdateInstaller.copyBaseSave(ctx.filesDir, built)?.let {
                        PrepareJob.log(Txt.s(R.string.log_save_copied, built.base ?: "", built.key))
                    }
                }
            }
            if (iso != null) run(iso, null)
            else if (updateTree == null) run(null, current)
            if (updateTree != null) {
                val key = UpdateInstaller.install(ctx, updateTree, ctx.filesDir, { l -> PrepareJob.log(l) },
                    { _, _ -> }, { PrepareJob.cancelRequested.get() })
                run(null, key)
            }
            pendingUpdate = null
            // Only reached when the preparation worked: offer the calibration once the game can open.
            ctx.getSharedPreferences(PREFS_NAME, MODE_PRIVATE).edit().putBoolean("calib_invite_pending", true).apply()
        }
        if (!started) return
        screen = Screen.LOADING
        syncUiState()
    }

    private fun startInstallModule() {
        val soFile = RecompPipeline.getBuiltGameSo(this, edition)
        if (!soFile.isFile) {
            appendLog(Txt.s(R.string.log_run_prepare_first))
            return
        }
        if (Build.VERSION.SDK_INT >= 26 && !packageManager.canRequestPackageInstalls()) {
            pendingInstallAfterPerm = true
            appendLog(Txt.s(R.string.log_grant_perm))
            val permIntent = Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:$packageName"))
            @Suppress("DEPRECATION")
            startActivityForResult(permIntent, REQ_INSTALL_PERM)
            return
        }
        val started = PrepareJob.start(this, PrepareJob.Kind.INSTALL) { ctx ->
            val signedApk = GameModulePackager.buildAndSignModuleApk(ctx) { PrepareJob.log(it) }
            GameModulePackager.installModuleApk(ctx, signedApk) { PrepareJob.log(it) }
        }
        if (!started) return
        screen = Screen.LOADING
        syncUiState()
    }

    private fun onTexBuildClicked() {
        if (PrepareJob.busy) {
            if (PrepareJob.kind == PrepareJob.Kind.TEXPACK) {
                PrepareJob.cancelRequested.set(true)
                appendLog(Txt.s(R.string.log_cancel_req))
            }
            return
        }
        if (ModuleState.evaluate(this, edition).readiness != ReadinessState.READY) {
            appendLog(Txt.s(R.string.log_tex_need_game))
            return
        }
        requestNotificationPermission()
        val queue = TexPack.isBuilt(this) && TexPack.queueCount(this) > 0
        val convert = !queue && TexPack.isBuilt(this) && TexPack.convertCount(this) > 0
        val dumpEdition = edition
        val started = PrepareJob.start(this, PrepareJob.Kind.TEXPACK) { ctx ->
            val progress = { f: Float, label: String -> PrepareJob.progress(ctx, f, label) }
            val cancelled = { PrepareJob.cancelRequested.get() }
            val n = if (queue) TexPack.processQueue(ctx, progress, cancelled) { PrepareJob.log(it) }
            else if (convert) TexPack.convert(ctx, progress, cancelled) { PrepareJob.log(it) }
            else TexPack.build(ctx, dumpEdition, progress, cancelled) { PrepareJob.log(it) }
            PrepareJob.log(Txt.s(R.string.log_tex_count, n))
        }
        if (!started) return
        screen = Screen.LOADING
        syncUiState()
    }

    private fun autoUpscaleQueue() {
        val prefs = getSharedPreferences(PREFS_NAME, MODE_PRIVATE)
        if (!prefs.getBoolean("texpack_auto", TEXPACK_AUTO_DEFAULT) || PrepareJob.busy || !TexPack.available(this) || !TexPack.isBuilt(this)) return
        val n = TexPack.queueCount(this)
        if (n == 0 || ModuleState.evaluate(this, edition).readiness != ReadinessState.READY) return
        val started = PrepareJob.start(this, PrepareJob.Kind.TEXPACK) { ctx ->
            val progress = { f: Float, label: String -> PrepareJob.progress(ctx, f, label) }
            val got = TexPack.processQueue(ctx, progress, { PrepareJob.cancelRequested.get() }) { PrepareJob.log(it) }
            PrepareJob.log(Txt.n(R.plurals.log_tex_auto_done, got))
        }
        if (started) {
            appendLog(Txt.n(R.plurals.log_tex_auto_start, n))
            syncUiState()
        }
    }

    private fun maybeInviteTexPack(ready: Boolean, avail: Boolean, built: Boolean) {
        val prefs = getSharedPreferences(PREFS_NAME, MODE_PRIVATE)
        if (!ready || !avail || PrepareJob.busy || showTexInvite || !prefs.getBoolean("tex_invite_pending", false)) return
        prefs.edit().putBoolean("tex_invite_pending", false).apply()
        if (built) return
        showTexInvite = true
        syncUiState()
    }

    /** Once ever, after a preparation: after the texture-pack offer, and only when the game can open. */
    private fun maybeInviteCalib(ready: Boolean) {
        val prefs = getSharedPreferences(PREFS_NAME, MODE_PRIVATE)
        if (!ready || PrepareJob.busy || showTexInvite || showCalibInvite) return
        if (!prefs.getBoolean("calib_invite_pending", false) || prefs.getBoolean("calib_prompted", false)) return
        showCalibInvite = true
        syncUiState()
    }

    private fun dismissCalibInvite() {
        showCalibInvite = false
        savePref { putBoolean("calib_prompted", true).putBoolean("calib_invite_pending", false) }
        syncUiState()
    }

    private fun removeTexPack() {
        if (PrepareJob.busy) return
        TexPack.remove(this)
        appendLog(Txt.s(R.string.log_pack_removed))
        syncUiState()
    }

    private fun startAppUpdate(info: AppUpdate.Info) {
        if (Build.VERSION.SDK_INT >= 26 && !packageManager.canRequestPackageInstalls()) {
            pendingAppUpdate = true
            startActivity(Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:$packageName")))
            return
        }
        appUpdateCancel = false
        appUpdateDownloading = true
        appUpdateProgress = 0f
        syncUiState()
        val app = applicationContext
        Thread {
            var err: String? = null
            try {
                val apk = AppUpdate.download(app, info, { f ->
                    runOnUiThread { appUpdateProgress = f; syncUiState() }
                }, { appUpdateCancel })
                AppUpdate.install(app, apk)
            } catch (_: AppUpdate.Cancelled) {
                err = Txt.s(R.string.au_cancelled)
            } catch (t: Throwable) {
                err = Txt.s(R.string.au_failed_nothing, t.message ?: t.toString())
            }
            runOnUiThread {
                appUpdateDownloading = false
                appUpdateInfo = null
                err?.let { Toast.makeText(app, it, Toast.LENGTH_LONG).show() }
                syncUiState()
            }
        }.start()
    }

    private fun exportPerfLogs() {
        val dir = LogShareProvider.logsDir(this)
        val names = LogShareProvider.SHARED_NAMES.filter { File(dir, it).isFile }
        if (names.isEmpty()) {
            appendLog(Txt.s(R.string.log_nothing_export))
            return
        }
        val uris = ArrayList<Uri>(names.map { LogShareProvider.uriFor(it) })
        val send = Intent(Intent.ACTION_SEND_MULTIPLE).apply {
            type = "text/plain"
            putParcelableArrayListExtra(Intent.EXTRA_STREAM, uris)
            putExtra(Intent.EXTRA_SUBJECT, Txt.s(R.string.export_subject))
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            clipData = ClipData.newRawUri("", uris[0]).also { cd ->
                uris.drop(1).forEach { cd.addItem(ClipData.Item(it)) }
            }
        }
        startActivity(Intent.createChooser(send, Txt.s(R.string.btn_export_perf)))
        appendLog(Txt.s(R.string.log_exporting, names.joinToString(", ")))
    }

    private fun buildGameIntent(prefs: SharedPreferences): Intent {
        return Intent(this, GameActivity::class.java).apply {
            putExtra(GameActivity.EXTRA_EDITION, edition)
            putExtra(GameActivity.EXTRA_RENDERER, prefs.getString("renderer", "vulkan") ?: "vulkan")
            putExtra(GameActivity.EXTRA_INTERNAL_SCALE, prefs.getString("internal_scale", "auto") ?: "auto")
            putExtra(GameActivity.EXTRA_TEX_FILTER, prefs.getString("tex_filter", "auto") ?: "auto")
            putExtra(GameActivity.EXTRA_PRESENT_FILTER, prefs.getString("present_filter", "sharp") ?: "sharp")
            putExtra(GameActivity.EXTRA_AA, prefs.getString("aa", "off") ?: "off")
            putExtra(GameActivity.EXTRA_HIGH_FPS, prefs.getString("high_fps", "auto") ?: "auto")
            putExtra(GameActivity.EXTRA_TEX_UPSCALE, prefs.getString("tex_upscale", "off") ?: "off")
            putExtra(GameActivity.EXTRA_HIGH_FPS_EFFECTS, prefs.getString("high_fps_effects", "on") ?: "on")
            putExtra(GameActivity.EXTRA_VIDEO_UPSCALE, prefs.getString("video_upscale", "on") ?: "on")
            putExtra(GameActivity.EXTRA_BGA_SMOOTH, prefs.getString("bga_smooth", "0") ?: "0")
            putExtra(GameActivity.EXTRA_SUBPIXEL, prefs.getBoolean("subpixel", true))
            putExtra(GameActivity.EXTRA_CONFIRM, prefs.getString("confirm", "auto") ?: "auto")
            putExtra(GameActivity.EXTRA_FEVER, prefs.getString("fever", "respect") ?: "respect")
            putExtra(GameActivity.EXTRA_SPEED, prefs.getString("speed", "respect") ?: "respect")
            putExtra(GameActivity.EXTRA_SCORE, prefs.getString("score", "respect") ?: "respect")
            putExtra(GameActivity.EXTRA_BUTTONS, prefs.getString("buttons", "auto") ?: "auto")
            putExtra(GameActivity.EXTRA_TRIGGERS_2T, prefs.getString("triggers_2t", "stick") ?: "stick")
            putExtra(GameActivity.EXTRA_KEYMAP, Keymap.normalize(prefs.getString("kbmap", "")))
            putExtra(GameActivity.EXTRA_UNLOCK, prefs.getBoolean("unlock", true))
            putExtra(GameActivity.EXTRA_UNLOCK_ITEMS, prefs.getBoolean("unlock_items", true))
            putExtra(GameActivity.EXTRA_AUDIO_LATENCY_MS, msPref("audio_latency_ms"))
            putExtra(GameActivity.EXTRA_AUDIO_OUTPUT, prefs.getString("audio_output", "stereo") ?: "stereo")
            putExtra(GameActivity.EXTRA_KEYSOUNDS, prefs.getString("keysounds", "buttons") ?: "buttons")
            putExtra(GameActivity.EXTRA_AUDIO_OFFSET, msPref("audio_offset"))
            putExtra(GameActivity.EXTRA_VIDEO_OFFSET, msPref("video_offset"))
            putExtra(GameActivity.EXTRA_TOUCH_MODE, prefs.getString("touch_mode", "auto") ?: "auto")
            putExtra(GameActivity.EXTRA_TOUCH_LAYOUT, prefs.getString("touch_layout", "adaptive") ?: "adaptive")
            putExtra(GameActivity.EXTRA_TOUCH_HEIGHT, prefs.getInt("touch_height", 0))
            putExtra(GameActivity.EXTRA_TOUCH_SIDE, prefs.getInt("touch_side", 0))
            putExtra(GameActivity.EXTRA_TOUCH_HAPTICS, prefs.getString("touch_haptics", "medium") ?: "medium")
            putExtra(GameActivity.EXTRA_VERBOSE, prefs.getBoolean("verbose", false))
            putExtra(GameActivity.EXTRA_AUDIO_DRIVER, prefs.getString("audio_driver", "auto") ?: "auto")
            putExtra(GameActivity.EXTRA_PERF, prefs.getBoolean("perf", false))
            putExtra(GameActivity.EXTRA_MIN_DELAY, if (prefs.getBoolean("min_delay", false)) 1000 else 0)
        }
    }

    private fun launchGame(calibrate: Boolean = false) {
        val status = ModuleState.evaluate(this, edition)
        if (status.readiness != ReadinessState.READY) {
            appendLog(Txt.s(R.string.log_module_not_ready, status.readiness.toString()))
            syncUiState()
            return
        }
        val prefs = getSharedPreferences(PREFS_NAME, MODE_PRIVATE)
        gameLaunched = true
        startActivity(buildGameIntent(prefs).putExtra(GameActivity.EXTRA_CALIBRATE, calibrate))
    }

    private fun appendLog(line: String) = PrepareJob.log(line)
}
