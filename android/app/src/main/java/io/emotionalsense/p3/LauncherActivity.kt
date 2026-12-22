package io.emotionalsense.p3

import android.annotation.SuppressLint
import android.app.Activity
import android.content.Context
import android.content.Intent
import android.content.SharedPreferences
import android.content.res.ColorStateList
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.ClipDrawable
import android.graphics.drawable.Drawable
import android.graphics.drawable.GradientDrawable
import android.graphics.drawable.LayerDrawable
import android.graphics.drawable.RippleDrawable
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.OpenableColumns
import android.provider.Settings
import android.text.Editable
import android.text.InputType
import android.text.SpannableString
import android.text.Spanned
import android.text.TextWatcher
import android.text.style.ForegroundColorSpan
import android.app.AlertDialog
import android.view.Gravity
import android.view.InputDevice
import android.view.KeyEvent
import android.view.MotionEvent
import android.view.View
import android.view.ViewGroup
import android.widget.AdapterView
import android.widget.ArrayAdapter
import android.widget.Button
import android.widget.CheckBox
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.HorizontalScrollView
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.ScrollView
import android.widget.Spinner
import android.widget.TextView
import java.io.File

class LauncherActivity : Activity(), PrepareJob.Listener {

    companion object {
        const val EXTRA_OPEN_SETTINGS = "open_settings"

        private const val REQ_PICK_ISO = 1001
        private const val REQ_INSTALL_PERM = 1002
        private const val REQ_NOTIF_PERM = 1003
        private const val REQ_PICK_UPDATE = 1004
        private const val STATE_ISO_URI = "iso_uri"
        private const val STATE_ISO_NAME = "iso_name"
        const val PREFS_NAME = "es_prefs"
        // Android only (user decision 2026-12-08): the automatic upscale of new textures is off until the player ticks it; the PC keeps it on.
        private const val TEXPACK_AUTO_DEFAULT = true

        private val COLOR_GREEN = Color.rgb(38, 214, 96)      // #26D660
        private val COLOR_GREEN_DARK = Color.rgb(24, 154, 68) // #189A44
        private val COLOR_LIME = Color.rgb(166, 255, 40)      // #A6FF28
        private val COLOR_CYAN = Color.rgb(40, 214, 255)      // #28D6FF
        private val COLOR_MAGENTA = Color.rgb(255, 54, 168)   // #FF36A8
        private val COLOR_AMBER = Color.rgb(245, 158, 11)     // #F59E0B
        private val COLOR_TEXT_PRIMARY = Color.parseColor("#F0F4F6")
        private val COLOR_TEXT_SECONDARY = Color.parseColor("#9AA4AE")
        private val COLOR_PANEL_BG = Color.parseColor("#CC0A0D10")
        private val COLOR_PANEL_BORDER = Color.parseColor("#2A343E")

        private val RENDERER_VALUES = listOf("vulkan", "software")
        private val RENDERER_LABELS get() = listOf(Txt.dflt("Vulkan"), "Software")  // i18n-ok

        private val SCALE_VALUES = listOf("auto", "1", "2", "3", "4")
        private val SCALE_LABELS get() = listOf(Txt.dflt(R.string.opt_auto), "1x", "2x", "3x", "4x")  // i18n-ok

        private val TEX_FILTER_VALUES = listOf("auto", "linear", "nearest")
        private val TEX_FILTER_LABELS get() = listOf(Txt.dflt(R.string.opt_auto), "Linear", "Nearest")  // i18n-ok

        private val PRESENT_VALUES = listOf("sharp", "nearest", "linear")
        private val PRESENT_LABELS get() = listOf(Txt.dflt(R.string.opt_sharp), "Nearest", "Linear")  // i18n-ok

        private val TEX_UPSCALE_VALUES = listOf("off", "lanczos")
        private val TEX_UPSCALE_LABELS get() = listOf(Txt.dflt(R.string.opt_off), Txt.s(R.string.tex_lanczos_mem))
        private val AA_VALUES = listOf("off", "ssaa2", "ssaa4")
        private val AA_LABELS get() = listOf(Txt.dflt(R.string.opt_off), "SSAA 2x", "SSAA 4x")  // i18n-ok

        private val HIGH_FPS_VALUES = listOf("auto", "off", "on")
        private val HIGH_FPS_LABELS get() = listOf(Txt.s(R.string.high_fps_auto), Txt.s(R.string.opt_off), Txt.s(R.string.opt_on))
        private val HIGH_FPS_FX_VALUES = listOf("on", "off")
        private val AUDIO_OFFSET_RANGE = -200..300
        private val VIDEO_OFFSET_RANGE = -200..200
        private val HIGH_FPS_FX_LABELS get() = listOf(Txt.dflt(R.string.opt_on), Txt.s(R.string.opt_off))

        private val BGA_VALUES = listOf("0", "blend")
        private val BGA_LABELS get() = listOf(Txt.dflt(R.string.opt_off), Txt.s(R.string.bga_blend))

        private val CONFIRM_VALUES = listOf("auto", "cross", "circle")
        private val CONFIRM_LABELS get() = listOf(Txt.dflt(R.string.opt_auto), Txt.s(R.string.confirm_cross), Txt.s(R.string.confirm_circle))

        private val RESPECT_ORIG_VALUES = listOf("respect", "original")
        private val FEVER_LABELS get() = listOf(Txt.dflt(R.string.opt_respect), Txt.s(R.string.opt_original))
        private val SPEED_LABELS get() = listOf(Txt.dflt(R.string.opt_respect), Txt.s(R.string.opt_original))
        private val SCORE_LABELS get() = listOf(Txt.dflt(R.string.opt_respect), Txt.s(R.string.opt_original))

        private val BUTTONS_VALUES = listOf("auto", "playstation", "xbox", "steamdeck", "switch")
        private val BUTTONS_LABELS get() = listOf(Txt.dflt(R.string.opt_auto), "PlayStation", "Xbox", "Steam Deck", "Switch")  // i18n-ok

        private val APP_UPDATE_VALUES = listOf("on", "off")
        private val APP_UPDATE_LABELS get() = listOf(Txt.dflt(R.string.opt_on), Txt.s(R.string.opt_off))
        private val TRIGGERS_VALUES = listOf("stick", "lr")
        private val TRIGGERS_LABELS get() = listOf(Txt.s(R.string.triggers_stick_def), Txt.s(R.string.triggers_lr))

        private val TAB_NAMES get() = listOf(Txt.s(R.string.tab_video), Txt.s(R.string.tab_textures), Txt.s(R.string.tab_controls), Txt.s(R.string.tab_rules), Txt.s(R.string.tab_general))
        // previous/next tab: shoulder and trigger, per style (the same table as launcher/es_buttons.py)
        private val TAB_PILLS = mapOf(
            "playstation" to listOf("L1/L2", "R1/R2"), "xbox" to listOf("LB/LT", "RB/RT"),
            "steamdeck" to listOf("L1/L2", "R1/R2"), "switch" to listOf("L/ZL", "R/ZR")
        )

        private val TOUCH_STYLE_VALUES = listOf("pad", "mixed", "gestures")
        private val TOUCH_STYLE_LABELS get() = listOf("PAD", Txt.dflt(R.string.touch_mixed), Txt.s(R.string.touch_gestures))  // i18n-ok
        private val TOUCH_MODE_VALUES = listOf("auto", "on", "off")
        private val TOUCH_MODE_LABELS get() = listOf(Txt.dflt(R.string.opt_auto), Txt.s(R.string.opt_always), Txt.s(R.string.opt_off))
        // SDL 2.30 lists OpenSL ES before AAudio, so "auto" is OpenSL ES; the other two force a driver.
        private val AUDIO_DRIVER_VALUES = listOf("auto", "aaudio", "openslES")
        private val AUDIO_DRIVER_LABELS get() = listOf(Txt.dflt(R.string.opt_automatic), "AAudio", "OpenSL ES")  // i18n-ok
    }

    private lateinit var tvHeaderMeta: TextView
    private lateinit var bannerContainer: LinearLayout
    private lateinit var tvBanner: TextView
    private lateinit var tvStatus: TextView
    private lateinit var tvIso: TextView
    private lateinit var btnPickIso: Button
    private lateinit var btnPrepare: Button
    private lateinit var btnUpdate: Button
    private lateinit var spEdition: Spinner
    private var pickerKeys: List<String> = emptyList()
    private var edition: String = Edition.DEFAULT       // the one the screen is about: the last used (pref "edition")
    private lateinit var btnInstallModule: Button
    private lateinit var btnPlay: Button
    private lateinit var progressBar: ProgressBar
    private lateinit var tvProgress: TextView

    // Jogabilidade
    private lateinit var spConfirm: Spinner
    private lateinit var spFever: Spinner
    private lateinit var spSpeed: Spinner
    private lateinit var spScore: Spinner
    private lateinit var spButtons: Spinner
    private lateinit var spTriggers: Spinner
    private lateinit var spAppUpdate: Spinner
    private lateinit var cbUnlock: CheckBox
    private lateinit var cbUnlockItems: CheckBox

    // Gráficos & Áudio
    private lateinit var spRenderer: Spinner
    private lateinit var spInternalScale: Spinner
    private lateinit var spTexFilter: Spinner
    private lateinit var spPresentFilter: Spinner
    private lateinit var spAa: Spinner
    private lateinit var spTexUpscale: Spinner
    private lateinit var spHighFps: Spinner
    private lateinit var spHighFpsFx: Spinner
    private lateinit var spBgaSmooth: Spinner
    private lateinit var cbSubpixel: CheckBox
    private lateinit var etLatency: EditText
    private lateinit var etAudioOffset: EditText
    private lateinit var etVideoOffset: EditText

    // Texturas de IA
    private lateinit var tvTexPack: TextView
    private lateinit var btnTexBuild: Button
    private lateinit var btnTexRemove: Button

    // Controles & Avançado
    private lateinit var spTouchMode: Spinner
    private lateinit var spTouchStyle: Spinner
    private lateinit var spAudioDriver: Spinner
    private lateinit var cbAutoLaunch: CheckBox
    private lateinit var cbTexAuto: CheckBox
    private var gameLaunched = false      // the game was started from here: on the way back, the queue may be upscaled (round 56)
    private lateinit var cbVerbose: CheckBox
    private lateinit var cbPerf: CheckBox
    private lateinit var cbMinDelay: CheckBox
    private lateinit var btnExportPerf: Button
    private lateinit var btnRestoreDefaults: Button

    // Option tabs (round 41e)
    private lateinit var pages: List<LinearLayout>
    private lateinit var tabViews: List<TextView>
    private lateinit var tvPillPrev: TextView
    private lateinit var tvPillNext: TextView
    private lateinit var tabScroll: HorizontalScrollView
    private var currentTab = 0
    private var padStyle = "playstation"
    private var lastTabSwitchMs = 0L
    private var triggerHeld = false
    private var texInviteShowing = false

    // Log
    private lateinit var btnToggleLog: Button
    private lateinit var logContainer: LinearLayout
    private lateinit var svLog: ScrollView
    private lateinit var tvLog: TextView
    private var logExpanded = false

    private var selectedIso: IsoExtractor.IsoSourceSpec? = null
    private var selectedIsoEdition: String? = null     // the edition of selectedIso (its SFO); null = unknown or not supported
    private var pendingUpdate: Uri? = null             // an update folder chosen with the disc: prepared right after the base
    private var pendingInstallAfterPerm = false
    private var suppressPrefCallbacks = false

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        val prefs = getSharedPreferences(PREFS_NAME, MODE_PRIVATE)
        // Debug builds only (adb experiments with the dump routes): forward the dump extras to the game.
        if (BuildConfig.DEBUG && intent?.hasExtra(GameActivity.EXTRA_DUMP_OUT) == true) {
            startActivity(Intent(this, GameActivity::class.java).putExtras(intent))
            finish()
            return
        }
        val openSettings = intent?.getBooleanExtra(EXTRA_OPEN_SETTINGS, false) == true
        val autoLaunch = prefs.getBoolean("auto_launch", true)
        edition = prefs.getString("edition", Edition.DEFAULT)?.takeIf { Edition.get(it) != null } ?: Edition.DEFAULT
        if (savedInstanceState == null && !openSettings && autoLaunch && !PrepareJob.busy) {
            val status = ModuleState.evaluate(this, edition)
            // a new version of the app known from an earlier check: the launcher opens once to say it (round 52)
            if (status.readiness == ReadinessState.READY && !AppUpdate.announce(this)) {
                startActivity(buildGameIntent(prefs))
                finish()
                return
            }
        }

        buildUi()
        loadPrefsToUi(prefs)

        // A job (prepare/install) outlives this activity: show what it logged so far and follow it.
        val history = PrepareJob.attach(this)
        if (history.isNotEmpty()) tvLog.text = history.joinToString("\n", postfix = "\n")
        if (PrepareJob.busy) {
            onProgress(PrepareJob.progressFrac, PrepareJob.progressLabel)
            setLogExpanded(true)
        }

        AppUpdate.checkAsync(this) { runOnUiThread { showAppUpdate() } }
        showAppUpdate()
        detectLocalIso()
        restoreSelectedIso(savedInstanceState)
        if (!PrepareJob.busy) initKitInBackground()
        refreshUiState()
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
        tvIso.text = Txt.s(R.string.iso_saf, name)
        identifyIso()
    }

    override fun onLog(line: String) {
        tvLog.append(line + "\n")
        svLog.post { svLog.fullScroll(ScrollView.FOCUS_DOWN) }
    }

    override fun onProgress(frac: Float, label: String) {
        progressBar.progress = (frac * 1000).toInt()
        tvProgress.text = label.ifEmpty { Txt.s(R.string.idle) }
    }

    override fun onFinished() {
        refreshUiState()
    }

    override fun onNewIntent(intent: Intent?) {
        super.onNewIntent(intent)
        if (intent != null) {
            setIntent(intent)
        }
        refreshUiState()
    }

    private var pendingAppUpdate = false
    private var appUpdateCancel = false

    /**
     * Round 53: the keyboard keys of each PSP action (USB or Bluetooth keyboard). The list shows the current keys; a tap waits for the
     * next key (onKeyDown of the dialog) and Esc/Back cancels. Stored as the preference "keymap" ("cross=z,..."), passed to the game as --keymap.
     */
    private fun showKeymapList() {
        val prefs = getSharedPreferences(PREFS_NAME, MODE_PRIVATE)
        val m = Keymap.parse(prefs.getString("keymap", ""))
        val items = Keymap.ACTIONS.indices.map { "${Keymap.LABELS[it]}:  ${m[Keymap.ACTIONS[it]].let { k -> if (k == "none") Txt.s(R.string.opt_none) else k }}" } +
            Txt.s(R.string.km_restore)
        AlertDialog.Builder(this)
            .setTitle(Txt.s(R.string.km_title))
            .setItems(items.toTypedArray()) { _, which ->
                if (which >= Keymap.ACTIONS.size) {
                    prefs.edit().putString("keymap", "").apply()
                    showKeymapList()
                } else captureKey(Keymap.ACTIONS[which], Keymap.LABELS[which])
            }
            .setNegativeButton(Txt.s(R.string.km_close), null)
            .show()
    }

    private fun captureKey(action: String, label: String) {
        val prefs = getSharedPreferences(PREFS_NAME, MODE_PRIVATE)
        val dlg = AlertDialog.Builder(this).setTitle(label)
            .setMessage(Txt.s(R.string.km_press))
            .create()
        dlg.setOnKeyListener { d, code, ev ->
            if (ev.action != KeyEvent.ACTION_DOWN || ev.repeatCount > 0) return@setOnKeyListener code != KeyEvent.KEYCODE_BACK
            if (code == KeyEvent.KEYCODE_ESCAPE || code == KeyEvent.KEYCODE_BACK) { d.dismiss(); showKeymapList(); return@setOnKeyListener true }
            val name = Keymap.nameOf(code) ?: return@setOnKeyListener false      // not a keyboard key (gamepad button, volume...): leave it to the system
            val m = Keymap.parse(prefs.getString("keymap", ""))
            if (Keymap.set(m, action, name)) {
                prefs.edit().putString("keymap", Keymap.serialize(m)).apply()
                d.dismiss(); showKeymapList()
            } else dlg.setMessage(Txt.s(R.string.km_bad, name))
            true
        }
        dlg.show()
    }

    /** Round 52: one dialog per run when a newer release is known (Update / Later / Skip this version). */
    private fun showAppUpdate() {
        val info = AppUpdate.pending(this) ?: return
        if (AppUpdate.announcedThisRun || isFinishing) return
        AppUpdate.announcedThisRun = true
        AlertDialog.Builder(this)
            .setTitle(Txt.s(R.string.au_title, info.version, BuildConfig.VERSION_NAME))
            .setMessage(info.notes)
            .setPositiveButton(Txt.s(R.string.au_update)) { _, _ -> startAppUpdate(info) }
            .setNeutralButton(Txt.s(R.string.au_later), null)
            .setNegativeButton(Txt.s(R.string.au_skip)) { _, _ -> AppUpdate.skip(this, info.version) }
            .show()
    }

    private fun startAppUpdate(info: AppUpdate.Info) {
        if (Build.VERSION.SDK_INT >= 26 && !packageManager.canRequestPackageInstalls()) {
            pendingAppUpdate = true
            startActivity(Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:$packageName")))
            return
        }
        appUpdateCancel = false
        val dlg = AlertDialog.Builder(this).setMessage(Txt.s(R.string.au_downloading))
            .setNegativeButton(Txt.s(R.string.btn_cancel)) { _, _ -> appUpdateCancel = true }.setCancelable(false).show()
        Thread {
            try {
                val apk = AppUpdate.download(this, info, {}, { appUpdateCancel })
                runOnUiThread { dlg.dismiss() }
                AppUpdate.install(this, apk)
            } catch (t: Throwable) {
                runOnUiThread {
                    dlg.dismiss()
                    val msg = if (t is AppUpdate.Cancelled) Txt.s(R.string.au_cancelled) else Txt.s(R.string.au_failed_nothing, t.message ?: "")
                    android.widget.Toast.makeText(this, msg, android.widget.Toast.LENGTH_LONG).show()
                }
            }
        }.start()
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
        } else {
            applyGameOptionChanges()
            refreshUiState()
            if (gameLaunched) {
                gameLaunched = false
                autoUpscaleQueue()
            }
        }
    }

    /**
     * Back from the game with the option on: the textures it queued are upscaled in the background, in the same service
     * as the pack's own build. Nothing runs during the game (a modest phone), and nothing is downloaded.
     */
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
            refreshUiState()
        }
    }

    /**
     * The game's options dialog (SELECT on the title, also the touch SELECT) writes the changed keys to
     * filesDir/launcher.json. Take them into the preferences once and delete the file so they are not
     * applied again. Only values the launcher itself offers are taken (the same list as the dialog's rows with android_n >= 0 in opt_text.c;
     * the AI pack, refresh rate, key trim and language are not options of the app).
     */
    /* a number outside the range (or half typed, like "-") is not saved; launching then uses 0 */
    private fun offsetOf(et: EditText, range: IntRange): Int = et.text.toString().toIntOrNull()?.takeIf { it in range } ?: 0

    private fun addOffsetRow(card: LinearLayout, label: String, key: String, range: IntRange): EditText {
        val row = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(0, dp(6), 0, 0)
        }
        val lbl = TextView(this).apply {
            text = label
            textSize = 13.5f
            setTextColor(COLOR_TEXT_PRIMARY)
        }
        val et = EditText(this).apply {
            inputType = InputType.TYPE_CLASS_NUMBER or InputType.TYPE_NUMBER_FLAG_SIGNED
            setTextColor(COLOR_TEXT_PRIMARY)
            setHintTextColor(COLOR_TEXT_SECONDARY)
            hint = "0"
            background = makeSpinnerBg()
            setPadding(dp(10), dp(7), dp(10), dp(7))
            textSize = 13.5f
            addTextChangedListener(object : TextWatcher {
                override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) {}
                override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) {}
                override fun afterTextChanged(s: Editable?) {
                    if (suppressPrefCallbacks) return
                    val v = s?.toString()?.toIntOrNull()
                    if (v != null && v in range) savePref { putInt(key, v) }
                }
            })
        }
        row.addView(lbl, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1.05f).apply { marginEnd = dp(8) })
        row.addView(et, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f))
        card.addView(row)
        return et
    }

    private fun applyGameOptionChanges() {
        val f = File(filesDir, "launcher.json")
        if (!f.isFile) return
        try {
            val j = org.json.JSONObject(f.readText())
            // launcher.json key -> (preference, allowed values)
            val map = mapOf(
                "button_style" to Pair("buttons", BUTTONS_VALUES), "triggers_2t" to Pair("triggers_2t", TRIGGERS_VALUES),
                "fever" to Pair("fever", RESPECT_ORIG_VALUES), "score" to Pair("score", RESPECT_ORIG_VALUES),
                "speed" to Pair("speed", RESPECT_ORIG_VALUES), "confirm" to Pair("confirm", CONFIRM_VALUES),
                "scale" to Pair("internal_scale", SCALE_VALUES), "present_filter" to Pair("present_filter", PRESENT_VALUES),
                "aa" to Pair("aa", AA_VALUES), "high_fps" to Pair("high_fps", HIGH_FPS_VALUES),
                "high_fps_effects" to Pair("high_fps_effects", HIGH_FPS_FX_VALUES), "bga_smooth" to Pair("bga_smooth", BGA_VALUES),
                "renderer" to Pair("renderer", RENDERER_VALUES),
                "tex_upscale" to Pair("tex_upscale", TEX_UPSCALE_VALUES), "app_update_check" to Pair("app_update_check", APP_UPDATE_VALUES),
            )
            savePref {
                for ((k, pv) in map) {
                    val v = j.optString(k, "")
                    if (v in pv.second) putString(pv.first, v)
                }
                for ((k, r) in listOf("audio_offset" to AUDIO_OFFSET_RANGE, "video_offset" to VIDEO_OFFSET_RANGE)) {
                    j.optString(k, "").toIntOrNull()?.takeIf { it in r }?.let { putInt(k, it) }
                }
                // round 65: booleans (the launcher's unlock options) and the automatic upscale ("on"/"off" in launcher.json, a boolean here)
                for (k in listOf("unlock", "unlock_items")) if (j.has(k) && j.opt(k) is Boolean) putBoolean(k, j.getBoolean(k))
                j.optString("texpack_auto", "").let { if (it == "on" || it == "off") putBoolean("texpack_auto", it == "on") }
                if (j.has("keymap")) putString("keymap", Keymap.normalize(j.optString("keymap", "")))   // round 53: the game's Keyboard list
            }
        } catch (_: Exception) {
            // damaged: dropped below, so it cannot be tried again at every resume
        }
        f.delete()
    }

    override fun onDestroy() {
        PrepareJob.detach(this)
        super.onDestroy()
    }

    private fun dp(v: Int): Int = (v * resources.displayMetrics.density).toInt()

    private fun boldItalicTypeface(): Typeface =
        Typeface.create(Typeface.SANS_SERIF, Typeface.BOLD_ITALIC)

    private fun makeAccentPanel(
        accentColor: Int,
        bgColor: Int = COLOR_PANEL_BG,
        borderColor: Int = COLOR_PANEL_BORDER
    ): Drawable {
        val radius = dp(8).toFloat()
        val body = GradientDrawable().apply {
            shape = GradientDrawable.RECTANGLE
            cornerRadius = radius
            setColor(bgColor)
            setStroke(dp(1), borderColor)
        }
        val bar = GradientDrawable().apply {
            shape = GradientDrawable.RECTANGLE
            cornerRadii = floatArrayOf(radius, radius, 0f, 0f, 0f, 0f, radius, radius)
            setColor(accentColor)
        }
        return LayerDrawable(arrayOf<Drawable>(body, bar)).apply {
            setLayerInset(1, 0, 0, 0, 0)
            setLayerWidth(1, dp(4))
            setLayerGravity(1, Gravity.START or Gravity.FILL_VERTICAL)
        }
    }

    private fun makeMetallicHeaderBg(): Drawable {
        val metal = GradientDrawable(
            GradientDrawable.Orientation.TOP_BOTTOM,
            intArrayOf(
                Color.rgb(112, 118, 124),
                Color.rgb(66, 70, 76),
                Color.rgb(34, 38, 43),
                Color.rgb(18, 21, 25)
            )
        ).apply {
            cornerRadius = dp(8).toFloat()
            setStroke(dp(1), Color.parseColor("#44505C"))
        }
        val neonRule = GradientDrawable(
            GradientDrawable.Orientation.LEFT_RIGHT,
            intArrayOf(COLOR_CYAN, COLOR_GREEN, COLOR_LIME)
        )
        return LayerDrawable(arrayOf<Drawable>(metal, neonRule)).apply {
            setLayerHeight(1, dp(3))
            setLayerGravity(1, Gravity.BOTTOM or Gravity.FILL_HORIZONTAL)
            setLayerInset(1, dp(6), 0, dp(6), 0)
        }
    }

    private fun makeSecondaryButtonBg(borderColor: Int, enabled: Boolean = true): Drawable {
        val fill = GradientDrawable(
            GradientDrawable.Orientation.TOP_BOTTOM,
            if (enabled) {
                intArrayOf(Color.parseColor("#252D36"), Color.parseColor("#13171D"))
            } else {
                intArrayOf(Color.parseColor("#161A20"), Color.parseColor("#0F1216"))
            }
        ).apply {
            cornerRadius = dp(7).toFloat()
            setStroke(dp(1), if (enabled) borderColor else Color.parseColor("#232B33"))
        }
        val rippleColor = ColorStateList.valueOf(Color.argb(64, Color.red(borderColor), Color.green(borderColor), Color.blue(borderColor)))
        return RippleDrawable(rippleColor, fill, fill)
    }

    private fun makePlayButtonBg(enabled: Boolean): Drawable {
        val fill = if (enabled) {
            GradientDrawable(
                GradientDrawable.Orientation.LEFT_RIGHT,
                intArrayOf(COLOR_GREEN, COLOR_GREEN_DARK)
            ).apply {
                cornerRadius = dp(7).toFloat()
                setStroke(dp(1), COLOR_LIME)
            }
        } else {
            GradientDrawable(
                GradientDrawable.Orientation.TOP_BOTTOM,
                intArrayOf(Color.parseColor("#171E1B"), Color.parseColor("#101412"))
            ).apply {
                cornerRadius = dp(7).toFloat()
                setStroke(dp(1), Color.parseColor("#233028"))
            }
        }
        val rippleColor = ColorStateList.valueOf(Color.argb(90, 166, 255, 40))
        return RippleDrawable(rippleColor, fill, fill)
    }

    private fun makeGradientProgressDrawable(): Drawable {
        val track = GradientDrawable().apply {
            shape = GradientDrawable.RECTANGLE
            cornerRadius = dp(4).toFloat()
            setColor(Color.parseColor("#0A0D10"))
            setStroke(dp(1), COLOR_PANEL_BORDER)
        }
        val fill = GradientDrawable(
            GradientDrawable.Orientation.LEFT_RIGHT,
            intArrayOf(COLOR_CYAN, COLOR_GREEN, COLOR_LIME)
        ).apply {
            cornerRadius = dp(4).toFloat()
        }
        val clip = ClipDrawable(fill, Gravity.START, ClipDrawable.HORIZONTAL)
        return LayerDrawable(arrayOf<Drawable>(track, clip)).apply {
            setId(0, android.R.id.background)
            setId(1, android.R.id.progress)
        }
    }

    private fun makeSpinnerBg(): Drawable {
        return GradientDrawable().apply {
            shape = GradientDrawable.RECTANGLE
            cornerRadius = dp(6).toFloat()
            setColor(Color.parseColor("#151B22"))
            setStroke(dp(1), COLOR_PANEL_BORDER)
        }
    }

    private fun makeSpinnerAdapter(labels: List<String>): ArrayAdapter<String> {
        return object : ArrayAdapter<String>(this, android.R.layout.simple_spinner_item, labels) {
            override fun getView(position: Int, convertView: View?, parent: ViewGroup): View {
                val v = super.getView(position, convertView, parent) as TextView
                v.setTextColor(COLOR_TEXT_PRIMARY)
                v.textSize = 13.5f
                v.setPadding(dp(10), dp(7), dp(22), dp(7))
                return v
            }

            override fun getDropDownView(position: Int, convertView: View?, parent: ViewGroup): View {
                val v = super.getDropDownView(position, convertView, parent) as TextView
                v.setTextColor(COLOR_TEXT_PRIMARY)
                v.setBackgroundColor(Color.parseColor("#141A21"))
                v.textSize = 14f
                v.setPadding(dp(14), dp(12), dp(14), dp(12))
                return v
            }
        }
    }

    private fun styleActionButton(btn: Button, label: String, borderColor: Int = Color.parseColor("#3A4654"), enabled: Boolean = true) {
        btn.text = label
        btn.isAllCaps = true
        btn.typeface = boldItalicTypeface()
        btn.textSize = 13f
        btn.isEnabled = enabled
        btn.setTextColor(if (enabled) COLOR_TEXT_PRIMARY else Color.parseColor("#5B6570"))
        btn.background = makeSecondaryButtonBg(borderColor, enabled)
        btn.setPadding(dp(12), dp(10), dp(12), dp(10))
        btn.minHeight = dp(42)
    }

    private fun addSectionCard(parent: LinearLayout, title: String, accentColor: Int = COLOR_CYAN): LinearLayout {
        val card = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            background = makeAccentPanel(accentColor)
            setPadding(dp(16), dp(12), dp(14), dp(12))
        }
        val header = TextView(this).apply {
            text = title.uppercase()
            textSize = 14f
            typeface = boldItalicTypeface()
            setTextColor(accentColor)
            setShadowLayer(4f, 0f, 1.5f, Color.argb(180, 0, 0, 0))
            setPadding(0, 0, 0, dp(8))
        }
        card.addView(header)
        val lp = LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.MATCH_PARENT,
            LinearLayout.LayoutParams.WRAP_CONTENT
        ).apply {
            bottomMargin = dp(12)
        }
        parent.addView(card, lp)
        return card
    }

    private fun addSpinnerRow(card: LinearLayout, label: String, labels: List<String>, onChanged: (Int) -> Unit): Spinner {
        val row = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(0, dp(4), 0, dp(4))
        }
        val tv = TextView(this).apply {
            text = label
            textSize = 13.5f
            setTextColor(COLOR_TEXT_PRIMARY)
        }
        val sp = Spinner(this).apply {
            adapter = makeSpinnerAdapter(labels)
            background = makeSpinnerBg()
            onItemSelectedListener = object : AdapterView.OnItemSelectedListener {
                override fun onItemSelected(parent: AdapterView<*>?, view: View?, position: Int, id: Long) {
                    if (!suppressPrefCallbacks) onChanged(position)
                }

                override fun onNothingSelected(parent: AdapterView<*>?) {}
            }
        }
        row.addView(tv, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1.05f).apply { marginEnd = dp(8) })
        row.addView(sp, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f))
        card.addView(row)
        return sp
    }

    private fun addHintRow(card: LinearLayout, text: String) {
        card.addView(TextView(this).apply {
            this.text = text
            textSize = 11.5f
            setTextColor(COLOR_TEXT_SECONDARY)
            setPadding(0, 0, 0, dp(6))
        })
    }

    private fun addCheckBoxRow(card: LinearLayout, label: String, onChanged: (Boolean) -> Unit): CheckBox {
        val tint = ColorStateList(
            arrayOf(
                intArrayOf(android.R.attr.state_checked),
                intArrayOf()
            ),
            intArrayOf(COLOR_GREEN, Color.parseColor("#788084"))
        )
        return CheckBox(this).apply {
            text = label
            textSize = 13.5f
            setTextColor(COLOR_TEXT_PRIMARY)
            buttonTintList = tint
            setPadding(dp(4), dp(5), 0, dp(5))
            setOnCheckedChangeListener { _, isChecked ->
                if (!suppressPrefCallbacks) onChanged(isChecked)
            }
            card.addView(this)
        }
    }

    @SuppressLint("ClickableViewAccessibility")
    private fun buildUi() {
        val stageFrame = FrameLayout(this)
        val stageBg = StageBackgroundView(this)
        stageFrame.addView(
            stageBg,
            FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT,
                FrameLayout.LayoutParams.MATCH_PARENT
            )
        )

        val outerScroll = ScrollView(this).apply {
            setBackgroundColor(Color.TRANSPARENT)
            isFillViewport = true
        }
        stageFrame.addView(
            outerScroll,
            FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT,
                FrameLayout.LayoutParams.MATCH_PARENT
            )
        )

        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(16), dp(14), dp(16), dp(20))
        }
        outerScroll.addView(root)

        // Metallic Header Strip matching es_theme.py
        val headerStrip = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            background = makeMetallicHeaderBg()
            setPadding(dp(14), dp(10), dp(14), dp(12))
        }

        val titleRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
        }

        val titleText = SpannableString("EMOTIONAL SENSE-P3").apply {
            val split = "EMOTIONAL SENSE-".length
            setSpan(ForegroundColorSpan(COLOR_TEXT_PRIMARY), 0, split, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
            setSpan(ForegroundColorSpan(COLOR_CYAN), split, length, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
        }
        val tvTitle = TextView(this).apply {
            text = titleText
            textSize = 20f
            typeface = boldItalicTypeface()
            setShadowLayer(6f, 1f, 2f, Color.argb(200, 0, 0, 0))
        }
        val badgeAndroid = TextView(this).apply {
            text = "ANDROID"  // i18n-ok
            textSize = 10.5f
            typeface = boldItalicTypeface()
            setTextColor(COLOR_LIME)
            setPadding(dp(8), dp(3), dp(8), dp(3))
            background = GradientDrawable().apply {
                cornerRadius = dp(4).toFloat()
                setColor(Color.parseColor("#11171D"))
                setStroke(dp(1), COLOR_CYAN)
            }
        }
        titleRow.addView(tvTitle, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f))
        titleRow.addView(badgeAndroid)
        headerStrip.addView(titleRow)

        tvHeaderMeta = TextView(this).apply {
            textSize = 11.5f
            setTextColor(Color.parseColor("#C2CBD4"))
            setPadding(0, dp(3), 0, 0)
        }
        headerStrip.addView(tvHeaderMeta)

        root.addView(
            headerStrip,
            LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.WRAP_CONTENT
            ).apply { bottomMargin = dp(12) }
        )

        // Prominent readiness banner
        bannerContainer = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            background = makeAccentPanel(COLOR_CYAN)
            setPadding(dp(16), dp(12), dp(14), dp(12))
        }
        tvBanner = TextView(this).apply {
            textSize = 14f
            typeface = boldItalicTypeface()
            setTextColor(COLOR_TEXT_PRIMARY)
            setShadowLayer(4f, 0f, 1.5f, Color.argb(180, 0, 0, 0))
        }
        bannerContainer.addView(tvBanner)
        root.addView(
            bannerContainer,
            LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.WRAP_CONTENT
            ).apply { bottomMargin = dp(12) }
        )

        // 1. Status / Preparação
        val prepCard = addSectionCard(root, Txt.s(R.string.sec_status), COLOR_GREEN)

        tvStatus = TextView(this).apply {
            textSize = 12f
            setTextColor(COLOR_TEXT_SECONDARY)
            setPadding(0, 0, 0, dp(6))
        }
        prepCard.addView(tvStatus)

        tvIso = TextView(this).apply {
            text = Txt.s(R.string.iso_none)
            textSize = 13f
            setTextColor(COLOR_TEXT_PRIMARY)
            setPadding(0, 0, 0, dp(10))
        }
        prepCard.addView(tvIso)

        val row1 = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
        }
        btnPickIso = Button(this).apply {
            setOnClickListener { pickIso() }
        }
        btnPrepare = Button(this).apply {
            setOnClickListener {
                if (PrepareJob.busy) {
                    PrepareJob.cancelRequested.set(true)
                    appendLog(Txt.s(R.string.log_cancel_req))
                } else {
                    startPrepare()
                }
            }
        }
        styleActionButton(btnPickIso, Txt.s(R.string.btn_pick_iso), COLOR_CYAN)
        styleActionButton(btnPrepare, Txt.s(R.string.btn_prepare), COLOR_CYAN)
        row1.addView(btnPickIso, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f).apply { marginEnd = dp(5) })
        row1.addView(btnPrepare, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f).apply { marginStart = dp(5) })
        prepCard.addView(row1)

        val row2 = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(0, dp(8), 0, 0)
        }
        btnInstallModule = Button(this).apply {
            setOnClickListener { startInstallModule() }
        }
        btnPlay = Button(this).apply {
            setOnClickListener { launchGame() }
        }
        styleActionButton(btnInstallModule, Txt.s(R.string.btn_install), COLOR_CYAN)
        row2.addView(btnInstallModule, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f).apply { marginEnd = dp(5) })
        row2.addView(btnPlay, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f).apply { marginStart = dp(5) })
        prepCard.addView(row2)

        // Round 51c: the edition played (two or more prepared) and the update of a prepared disc (a folder with its PBOOT.PBP)
        spEdition = addSpinnerRow(prepCard, Txt.s(R.string.row_edition), emptyList()) { i ->
            val k = pickerKeys.getOrNull(i)
            if (k != null && k != edition) {
                edition = k
                savePref { putString("edition", k) }
                refreshUiState()
            }
        }
        btnUpdate = Button(this).apply { setOnClickListener { pickUpdate() } }
        styleActionButton(btnUpdate, Txt.s(R.string.btn_update), COLOR_CYAN)
        prepCard.addView(btnUpdate, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT).apply { topMargin = dp(8) })

        progressBar = ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal).apply {
            max = 1000
            progress = 0
            progressDrawable = makeGradientProgressDrawable()
        }
        prepCard.addView(
            progressBar,
            LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                dp(8)
            ).apply { topMargin = dp(12) }
        )

        tvProgress = TextView(this).apply {
            text = Txt.s(R.string.idle)
            textSize = 12f
            setTextColor(COLOR_TEXT_SECONDARY)
            setPadding(0, dp(5), 0, 0)
        }
        prepCard.addView(tvProgress)

        // Option tabs (round 41e): Vídeo, Texturas, Controles, Regras do jogo, Geral. Touch, or L1/R1 and L2/R2 on
        // a controller, or Q/E and Ctrl+Tab on a keyboard.
        pages = List(TAB_NAMES.size) { LinearLayout(this).apply { orientation = LinearLayout.VERTICAL } }
        val tabBar = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(0, 0, 0, dp(10))
        }
        fun pill() = TextView(this).apply {
            textSize = 11f
            typeface = boldItalicTypeface()
            setTextColor(COLOR_TEXT_PRIMARY)
            setPadding(dp(6), dp(3), dp(6), dp(3))
            background = GradientDrawable().apply {
                cornerRadius = dp(4).toFloat()
                setColor(Color.parseColor("#11171D"))
                setStroke(dp(1), COLOR_PANEL_BORDER)
            }
        }
        tvPillPrev = pill().apply { setOnClickListener { switchTab(-1) } }
        tvPillNext = pill().apply { setOnClickListener { switchTab(1) } }
        val tabRow = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        tabViews = TAB_NAMES.mapIndexed { i, name ->
            TextView(this).apply {
                text = name
                textSize = 14f
                typeface = boldItalicTypeface()
                setPadding(dp(11), dp(8), dp(11), dp(8))
                setOnClickListener { selectTab(i) }
                tabRow.addView(this)
            }
        }
        tabScroll = HorizontalScrollView(this).apply {
            isHorizontalScrollBarEnabled = false
            addView(tabRow)
        }
        tabBar.addView(tvPillPrev)
        tabBar.addView(tabScroll, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f).apply {
            marginStart = dp(4); marginEnd = dp(4)
        })
        tabBar.addView(tvPillNext)
        root.addView(tabBar)
        pages.forEach { root.addView(it) }
        val controlsCard = addSectionCard(pages[2], Txt.s(R.string.sec_controls), COLOR_CYAN)
        val rulesCard = addSectionCard(pages[3], Txt.s(R.string.sec_rules), COLOR_CYAN)
        val texOptCard = addSectionCard(pages[1], Txt.s(R.string.sec_textures), COLOR_MAGENTA)
        val audioCard = addSectionCard(pages[4], Txt.s(R.string.sec_audio), COLOR_CYAN)
        spConfirm = addSpinnerRow(controlsCard, Txt.s(R.string.row_confirm), CONFIRM_LABELS) { pos ->
            savePref { putString("confirm", CONFIRM_VALUES.getOrElse(pos) { "auto" }) }
        }
        spFever = addSpinnerRow(rulesCard, Txt.s(R.string.row_fever), FEVER_LABELS) { pos ->
            savePref { putString("fever", RESPECT_ORIG_VALUES.getOrElse(pos) { "respect" }) }
        }
        spSpeed = addSpinnerRow(rulesCard, Txt.s(R.string.row_speed), SPEED_LABELS) { pos ->
            savePref { putString("speed", RESPECT_ORIG_VALUES.getOrElse(pos) { "respect" }) }
        }
        spScore = addSpinnerRow(rulesCard, Txt.s(R.string.row_score), SCORE_LABELS) { pos ->
            savePref { putString("score", RESPECT_ORIG_VALUES.getOrElse(pos) { "respect" }) }
        }
        spButtons = addSpinnerRow(controlsCard, Txt.s(R.string.row_buttons), BUTTONS_LABELS) { pos ->
            savePref { putString("buttons", BUTTONS_VALUES.getOrElse(pos) { "auto" }) }
        }
        spTriggers = addSpinnerRow(controlsCard, Txt.s(R.string.row_triggers), TRIGGERS_LABELS) { pos ->
            savePref { putString("triggers_2t", TRIGGERS_VALUES.getOrElse(pos) { "stick" }) }
        }
        val btnKeyboard = Button(this).apply { setOnClickListener { showKeymapList() } }
        styleActionButton(btnKeyboard, Txt.s(R.string.btn_keyboard), COLOR_PANEL_BORDER)
        controlsCard.addView(btnKeyboard, LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.WRAP_CONTENT).apply { topMargin = dp(6) })
        cbUnlock = addCheckBoxRow(rulesCard, Txt.s(R.string.cb_unlock)) { checked ->
            savePref { putBoolean("unlock", checked) }
        }
        cbUnlockItems = addCheckBoxRow(rulesCard, Txt.s(R.string.cb_unlock_items)) { checked ->
            savePref { putBoolean("unlock_items", checked) }
        }

        // 3. Gráficos & Áudio
        val gfxCard = addSectionCard(pages[0], Txt.s(R.string.sec_video), COLOR_CYAN)
        spRenderer = addSpinnerRow(gfxCard, Txt.s(R.string.row_renderer), RENDERER_LABELS) { pos ->
            savePref { putString("renderer", RENDERER_VALUES.getOrElse(pos) { "vulkan" }) }
        }
        spInternalScale = addSpinnerRow(gfxCard, Txt.s(R.string.row_scale), SCALE_LABELS) { pos ->
            savePref { putString("internal_scale", SCALE_VALUES.getOrElse(pos) { "auto" }) }
            updateDrawWarn()
        }
        spTexFilter = addSpinnerRow(gfxCard, Txt.s(R.string.row_tex_filter), TEX_FILTER_LABELS) { pos ->
            savePref { putString("tex_filter", TEX_FILTER_VALUES.getOrElse(pos) { "auto" }) }
        }
        spPresentFilter = addSpinnerRow(gfxCard, Txt.s(R.string.row_present), PRESENT_LABELS) { pos ->
            savePref { putString("present_filter", PRESENT_VALUES.getOrElse(pos) { "sharp" }) }
        }
        spAa = addSpinnerRow(gfxCard, Txt.s(R.string.row_aa), AA_LABELS) { pos ->
            savePref { putString("aa", AA_VALUES.getOrElse(pos) { "off" }) }
            updateDrawWarn()
        }
        tvDrawWarn = TextView(this).apply {
            textSize = 12f
            setTextColor(COLOR_AMBER)
            visibility = View.GONE
        }
        gfxCard.addView(tvDrawWarn)
        spTexUpscale = addSpinnerRow(texOptCard, Txt.s(R.string.row_tex_upscale), TEX_UPSCALE_LABELS) { pos ->
            savePref { putString("tex_upscale", TEX_UPSCALE_VALUES.getOrElse(pos) { "off" }) }
        }
        cbTexAuto = addCheckBoxRow(texOptCard, Txt.s(R.string.cb_tex_auto)) { checked ->
            savePref { putBoolean("texpack_auto", checked) }
        }
        spHighFps = addSpinnerRow(gfxCard, Txt.s(R.string.row_high_fps), HIGH_FPS_LABELS) { pos ->
            savePref { putString("high_fps", HIGH_FPS_VALUES.getOrElse(pos) { "auto" }) }
        }
        spHighFpsFx = addSpinnerRow(gfxCard, Txt.s(R.string.row_high_fps_fx), HIGH_FPS_FX_LABELS) { pos ->
            savePref { putString("high_fps_effects", HIGH_FPS_FX_VALUES.getOrElse(pos) { "on" }) }
        }
        spBgaSmooth = addSpinnerRow(gfxCard, Txt.s(R.string.row_bga), BGA_LABELS) { pos ->
            savePref { putString("bga_smooth", BGA_VALUES.getOrElse(pos) { "0" }) }
        }
        cbSubpixel = addCheckBoxRow(gfxCard, Txt.s(R.string.cb_subpixel)) { checked ->
            savePref { putBoolean("subpixel", checked) }
        }

        val latRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(0, dp(6), 0, 0)
        }
        val lblLat = TextView(this).apply {
            text = Txt.s(R.string.lbl_latency)
            textSize = 13.5f
            setTextColor(COLOR_TEXT_PRIMARY)
        }
        etLatency = EditText(this).apply {
            inputType = InputType.TYPE_CLASS_NUMBER
            setTextColor(COLOR_TEXT_PRIMARY)
            setHintTextColor(COLOR_TEXT_SECONDARY)
            hint = "70"
            background = makeSpinnerBg()
            setPadding(dp(10), dp(7), dp(10), dp(7))
            textSize = 13.5f
            addTextChangedListener(object : TextWatcher {
                override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) {}
                override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) {}
                override fun afterTextChanged(s: Editable?) {
                    if (suppressPrefCallbacks) return
                    val v = s?.toString()?.toIntOrNull()
                    if (v != null && v in 10..500) {
                        savePref { putInt("audio_latency_ms", v) }
                    }
                }
            })
        }
        latRow.addView(lblLat, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1.05f).apply { marginEnd = dp(8) })
        latRow.addView(etLatency, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f))
        audioCard.addView(latRow)
        etAudioOffset = addOffsetRow(audioCard, Txt.s(R.string.lbl_audio_offset), "audio_offset", AUDIO_OFFSET_RANGE)
        etVideoOffset = addOffsetRow(gfxCard, Txt.s(R.string.lbl_video_offset), "video_offset", VIDEO_OFFSET_RANGE)

        // 3b. Texturas de IA (round 41d): the pack is made on the phone from the player's own disc
        val texCard = addSectionCard(pages[1], Txt.s(R.string.sec_ai_textures), COLOR_MAGENTA)
        tvTexPack = TextView(this).apply {
            textSize = 12.5f
            setTextColor(COLOR_TEXT_SECONDARY)
            setPadding(0, 0, 0, dp(8))
        }
        texCard.addView(tvTexPack)
        val texRow = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        btnTexBuild = Button(this).apply { setOnClickListener { onTexBuildClicked() } }
        btnTexRemove = Button(this).apply { setOnClickListener { removeTexPack() } }
        styleActionButton(btnTexBuild, Txt.s(R.string.btn_tex_build), COLOR_MAGENTA)
        styleActionButton(btnTexRemove, Txt.s(R.string.btn_tex_remove), COLOR_PANEL_BORDER)
        texRow.addView(btnTexBuild, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f).apply { marginEnd = dp(5) })
        texRow.addView(btnTexRemove, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f).apply { marginStart = dp(5) })
        texCard.addView(texRow)

        // 4. Controles & Avançado
        val advCard = addSectionCard(pages[4], Txt.s(R.string.sec_general), COLOR_CYAN)
        spTouchMode = addSpinnerRow(controlsCard, Txt.s(R.string.row_touch_mode), TOUCH_MODE_LABELS) { pos ->
            savePref { putString("touch_mode", TOUCH_MODE_VALUES.getOrElse(pos) { "auto" }) }
        }
        // Same setting as the switch at the top of the game screen (TouchStyle): a file both processes read.
        spTouchStyle = addSpinnerRow(controlsCard, Txt.s(R.string.row_touch_style), TOUCH_STYLE_LABELS) { pos ->
            TouchStyle.write(this, TOUCH_STYLE_VALUES.getOrElse(pos) { "pad" })
        }
        addHintRow(controlsCard, Txt.s(R.string.hint_touch))
        spAudioDriver = addSpinnerRow(audioCard, Txt.s(R.string.row_audio_driver), AUDIO_DRIVER_LABELS) { pos ->
            savePref { putString("audio_driver", AUDIO_DRIVER_VALUES.getOrElse(pos) { "auto" }) }
        }
        spAppUpdate = addSpinnerRow(advCard, Txt.s(R.string.row_app_update), APP_UPDATE_LABELS) { pos ->
            savePref { putString("app_update_check", APP_UPDATE_VALUES.getOrElse(pos) { "on" }) }
        }
        cbAutoLaunch = addCheckBoxRow(advCard, Txt.s(R.string.cb_auto_launch)) { checked ->
            savePref { putBoolean("auto_launch", checked) }
        }
        cbVerbose = addCheckBoxRow(advCard, Txt.s(R.string.cb_verbose)) { checked ->
            savePref { putBoolean("verbose", checked) }
        }
        cbPerf = addCheckBoxRow(advCard, Txt.s(R.string.cb_perf)) { checked ->
            savePref { putBoolean("perf", checked) }
        }
        cbMinDelay = addCheckBoxRow(advCard, Txt.s(R.string.cb_min_delay)) { checked ->
            savePref { putBoolean("min_delay", checked) }
        }
        btnRestoreDefaults = Button(this).apply {
            setOnClickListener { restoreDefaults() }
        }
        styleActionButton(btnRestoreDefaults, Txt.s(R.string.btn_restore), COLOR_PANEL_BORDER)
        advCard.addView(
            btnRestoreDefaults,
            LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.WRAP_CONTENT,
                LinearLayout.LayoutParams.WRAP_CONTENT
            ).apply { topMargin = dp(8) }
        )

        // 5. Área de Log expansível / rolável
        val logCard = addSectionCard(pages[4], Txt.s(R.string.sec_diag), Color.parseColor("#788084"))
        btnToggleLog = Button(this).apply {
            gravity = Gravity.START or Gravity.CENTER_VERTICAL
            setOnClickListener { setLogExpanded(!logExpanded) }
        }
        styleActionButton(btnToggleLog, "▸ " + Txt.s(R.string.log_title), COLOR_PANEL_BORDER)  // i18n-ok
        logCard.addView(btnToggleLog)
        btnExportPerf = Button(this).apply {
            setOnClickListener { exportPerfLogs() }
        }
        styleActionButton(btnExportPerf, Txt.s(R.string.btn_export_perf), COLOR_PANEL_BORDER)
        logCard.addView(
            btnExportPerf,
            LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.WRAP_CONTENT,
                LinearLayout.LayoutParams.WRAP_CONTENT
            ).apply { topMargin = dp(8) }
        )

        logContainer = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            visibility = View.GONE
            setPadding(0, dp(8), 0, 0)
        }
        tvLog = TextView(this).apply {
            typeface = Typeface.MONOSPACE
            textSize = 11f
            setTextColor(Color.parseColor("#C9D1D9"))
        }
        svLog = ScrollView(this).apply {
            background = GradientDrawable().apply {
                cornerRadius = dp(6).toFloat()
                setColor(Color.parseColor("#E6070A0D"))
                setStroke(dp(1), COLOR_PANEL_BORDER)
            }
            setPadding(dp(8), dp(8), dp(8), dp(8))
            addView(tvLog)
            setOnTouchListener { v, event ->
                when (event.actionMasked) {
                    MotionEvent.ACTION_DOWN, MotionEvent.ACTION_MOVE ->
                        v.parent?.requestDisallowInterceptTouchEvent(true)
                    MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL ->
                        v.parent?.requestDisallowInterceptTouchEvent(false)
                }
                false
            }
        }
        logContainer.addView(
            svLog,
            LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(220))
        )
        logCard.addView(logContainer)

        setContentView(stageFrame)
        selectTab(0)
    }

    // -- option tabs ----------------------------------------------------------------------------------------

    private fun selectTab(i: Int) {
        currentTab = i.coerceIn(0, TAB_NAMES.size - 1)
        pages.forEachIndexed { k, pg -> pg.visibility = if (k == currentTab) View.VISIBLE else View.GONE }
        tabViews.forEachIndexed { k, tv ->
            val on = k == currentTab
            tv.setTextColor(if (on) COLOR_LIME else COLOR_TEXT_SECONDARY)
            tv.background = if (on) GradientDrawable().apply { setColor(Color.parseColor("#1A2A14")); setStroke(dp(1), COLOR_LIME); cornerRadius = dp(5).toFloat() } else null
        }
        tabViews[currentTab].let { v -> tabScroll.post { tabScroll.smoothScrollTo(v.left - dp(20), 0) } }
        updateTabPills()
    }

    private fun switchTab(d: Int) {
        val now = android.os.SystemClock.uptimeMillis()
        if (now - lastTabSwitchMs < 200) return            // a trigger reports both a key and an axis
        lastTabSwitchMs = now
        selectTab((currentTab + d + TAB_NAMES.size) % TAB_NAMES.size)
    }

    /** The symbols on the tab bar: the style chosen in the options, or (auto) that of the controller used last. */
    private fun updateTabPills() {
        val chosen = getSharedPreferences(PREFS_NAME, MODE_PRIVATE).getString("buttons", "auto") ?: "auto"
        val pills = TAB_PILLS[if (chosen in TAB_PILLS) chosen else padStyle] ?: TAB_PILLS.getValue("playstation")
        tvPillPrev.text = pills[0]
        tvPillNext.text = pills[1]
    }

    private fun noteDevice(dev: InputDevice?) {
        if (dev == null || (dev.sources and InputDevice.SOURCE_GAMEPAD) == 0) return
        val s = when (dev.vendorId) { 0x054c -> "playstation"; 0x057e -> "switch"; 0x28de -> "steamdeck"; else -> "xbox" }
        if (s != padStyle) { padStyle = s; updateTabPills() }
    }

    override fun dispatchKeyEvent(ev: KeyEvent): Boolean {
        if (ev.action == KeyEvent.ACTION_DOWN && ev.repeatCount == 0 && !texInviteShowing) {
            val typing = currentFocus is EditText
            val d = when (ev.keyCode) {
                KeyEvent.KEYCODE_BUTTON_L1, KeyEvent.KEYCODE_BUTTON_L2 -> -1
                KeyEvent.KEYCODE_BUTTON_R1, KeyEvent.KEYCODE_BUTTON_R2 -> 1
                KeyEvent.KEYCODE_Q -> if (typing) 0 else -1
                KeyEvent.KEYCODE_E -> if (typing) 0 else 1
                KeyEvent.KEYCODE_TAB -> if (ev.isCtrlPressed) (if (ev.isShiftPressed) -1 else 1) else 0
                else -> 0
            }
            if (d != 0) {
                noteDevice(ev.device)
                switchTab(d)
                return true
            }
        }
        return super.dispatchKeyEvent(ev)
    }

    /** Analog triggers (pads that report L2/R2 only as an axis). */
    override fun onGenericMotionEvent(ev: MotionEvent): Boolean {
        if ((ev.source and InputDevice.SOURCE_JOYSTICK) != 0 && ev.action == MotionEvent.ACTION_MOVE) {
            val l = maxOf(ev.getAxisValue(MotionEvent.AXIS_LTRIGGER), ev.getAxisValue(MotionEvent.AXIS_BRAKE))
            val r = maxOf(ev.getAxisValue(MotionEvent.AXIS_RTRIGGER), ev.getAxisValue(MotionEvent.AXIS_GAS))
            val held = l > 0.7f || r > 0.7f
            if (held && !triggerHeld && !texInviteShowing) {
                noteDevice(ev.device)
                switchTab(if (l > 0.7f) -1 else 1)
            }
            triggerHeld = held
        }
        return super.onGenericMotionEvent(ev)
    }

    private fun setLogExpanded(expanded: Boolean) {
        logExpanded = expanded
        logContainer.visibility = if (expanded) View.VISIBLE else View.GONE
        btnToggleLog.text = (if (expanded) "▾ " else "▸ ") + Txt.s(R.string.log_title).uppercase()
        if (expanded) {
            svLog.post { svLog.fullScroll(ScrollView.FOCUS_DOWN) }
        }
    }

    private lateinit var tvDrawWarn: TextView

    /** Warns when scale x AA factor passes 2x: the game draws that many times 480x272 (heavy on a mid-range phone). */
    private fun updateDrawWarn() {
        val sc = SCALE_VALUES.getOrElse(spInternalScale.selectedItemPosition) { "auto" }
        val scale = sc.toIntOrNull()
            ?: (minOf(resources.displayMetrics.widthPixels, resources.displayMetrics.heightPixels) + 271) / 272
        val factor = when (AA_VALUES.getOrElse(spAa.selectedItemPosition) { "off" }) { "ssaa2" -> 2; "ssaa4" -> 4; else -> 1 }
        val drawn = minOf(scale.coerceIn(1, 4) * factor, 8)
        tvDrawWarn.visibility = if (drawn > 2) View.VISIBLE else View.GONE
        tvDrawWarn.text = Txt.s(R.string.draw_warn, drawn)
    }

    private fun savePref(block: SharedPreferences.Editor.() -> Unit) {
        getSharedPreferences(PREFS_NAME, MODE_PRIVATE).edit().apply(block).apply()
    }

    private fun loadPrefsToUi(prefs: SharedPreferences) {
        suppressPrefCallbacks = true
        try {
            fun selectValue(sp: Spinner, values: List<String>, value: String) {
                val idx = values.indexOf(value)
                sp.setSelection(if (idx >= 0) idx else 0, false)
            }

            selectValue(spConfirm, CONFIRM_VALUES, prefs.getString("confirm", "auto") ?: "auto")
            selectValue(spFever, RESPECT_ORIG_VALUES, prefs.getString("fever", "respect") ?: "respect")
            selectValue(spSpeed, RESPECT_ORIG_VALUES, prefs.getString("speed", "respect") ?: "respect")
            selectValue(spScore, RESPECT_ORIG_VALUES, prefs.getString("score", "respect") ?: "respect")
            selectValue(spButtons, BUTTONS_VALUES, prefs.getString("buttons", "auto") ?: "auto")
            selectValue(spAppUpdate, APP_UPDATE_VALUES, prefs.getString("app_update_check", "on") ?: "on")
            selectValue(spTriggers, TRIGGERS_VALUES, prefs.getString("triggers_2t", "stick") ?: "stick")
            cbUnlock.isChecked = prefs.getBoolean("unlock", true)
            cbUnlockItems.isChecked = prefs.getBoolean("unlock_items", true)

            selectValue(spRenderer, RENDERER_VALUES, prefs.getString("renderer", "vulkan") ?: "vulkan")
            selectValue(spInternalScale, SCALE_VALUES, prefs.getString("internal_scale", "auto") ?: "auto")
            selectValue(spTexFilter, TEX_FILTER_VALUES, prefs.getString("tex_filter", "auto") ?: "auto")
            selectValue(spPresentFilter, PRESENT_VALUES, prefs.getString("present_filter", "sharp") ?: "sharp")
            selectValue(spAa, AA_VALUES, prefs.getString("aa", "off") ?: "off")
            selectValue(spTexUpscale, TEX_UPSCALE_VALUES, prefs.getString("tex_upscale", "off") ?: "off")
            selectValue(spHighFps, HIGH_FPS_VALUES, prefs.getString("high_fps", "auto") ?: "auto")
            selectValue(spHighFpsFx, HIGH_FPS_FX_VALUES, prefs.getString("high_fps_effects", "on") ?: "on")
            updateDrawWarn()
            selectValue(spBgaSmooth, BGA_VALUES, prefs.getString("bga_smooth", "0") ?: "0")
            cbSubpixel.isChecked = prefs.getBoolean("subpixel", true)
            etLatency.setText(prefs.getInt("audio_latency_ms", 70).coerceIn(10, 500).toString())
            etAudioOffset.setText(prefs.getInt("audio_offset", 0).coerceIn(AUDIO_OFFSET_RANGE).toString())
            etVideoOffset.setText(prefs.getInt("video_offset", 0).coerceIn(VIDEO_OFFSET_RANGE).toString())

            selectValue(spTouchMode, TOUCH_MODE_VALUES, prefs.getString("touch_mode", "auto") ?: "auto")
            selectValue(spTouchStyle, TOUCH_STYLE_VALUES, TouchStyle.read(this))
            selectValue(spAudioDriver, AUDIO_DRIVER_VALUES, prefs.getString("audio_driver", "auto") ?: "auto")
            cbAutoLaunch.isChecked = prefs.getBoolean("auto_launch", true)
            cbTexAuto.isChecked = prefs.getBoolean("texpack_auto", TEXPACK_AUTO_DEFAULT)
            cbVerbose.isChecked = prefs.getBoolean("verbose", false)
            cbPerf.isChecked = prefs.getBoolean("perf", false)
            cbMinDelay.isChecked = prefs.getBoolean("min_delay", false)
        } finally {
            suppressPrefCallbacks = false
        }
    }

    private fun persistAllUiToPrefs(): SharedPreferences {
        val prefs = getSharedPreferences(PREFS_NAME, MODE_PRIVATE)
        val latency = etLatency.text.toString().toIntOrNull()?.coerceIn(10, 500) ?: 70
        if (etLatency.text.toString() != latency.toString()) {
            suppressPrefCallbacks = true
            etLatency.setText(latency.toString())
            suppressPrefCallbacks = false
        }
        prefs.edit()
            .putString("confirm", CONFIRM_VALUES.getOrElse(spConfirm.selectedItemPosition) { "auto" })
            .putString("fever", RESPECT_ORIG_VALUES.getOrElse(spFever.selectedItemPosition) { "respect" })
            .putString("speed", RESPECT_ORIG_VALUES.getOrElse(spSpeed.selectedItemPosition) { "respect" })
            .putString("score", RESPECT_ORIG_VALUES.getOrElse(spScore.selectedItemPosition) { "respect" })
            .putString("buttons", BUTTONS_VALUES.getOrElse(spButtons.selectedItemPosition) { "auto" })
            .putString("triggers_2t", TRIGGERS_VALUES.getOrElse(spTriggers.selectedItemPosition) { "stick" })
            .putString("app_update_check", APP_UPDATE_VALUES.getOrElse(spAppUpdate.selectedItemPosition) { "on" })
            .putBoolean("unlock", cbUnlock.isChecked)
            .putBoolean("unlock_items", cbUnlockItems.isChecked)
            .putString("renderer", RENDERER_VALUES.getOrElse(spRenderer.selectedItemPosition) { "vulkan" })
            .putString("internal_scale", SCALE_VALUES.getOrElse(spInternalScale.selectedItemPosition) { "auto" })
            .putString("tex_filter", TEX_FILTER_VALUES.getOrElse(spTexFilter.selectedItemPosition) { "auto" })
            .putString("present_filter", PRESENT_VALUES.getOrElse(spPresentFilter.selectedItemPosition) { "sharp" })
            .putString("aa", AA_VALUES.getOrElse(spAa.selectedItemPosition) { "off" })
            .putString("tex_upscale", TEX_UPSCALE_VALUES.getOrElse(spTexUpscale.selectedItemPosition) { "off" })
            .putString("high_fps", HIGH_FPS_VALUES.getOrElse(spHighFps.selectedItemPosition) { "auto" })
            .putString("high_fps_effects", HIGH_FPS_FX_VALUES.getOrElse(spHighFpsFx.selectedItemPosition) { "on" })
            .putString("bga_smooth", BGA_VALUES.getOrElse(spBgaSmooth.selectedItemPosition) { "0" })
            .putBoolean("subpixel", cbSubpixel.isChecked)
            .putInt("audio_latency_ms", latency)
            .putInt("audio_offset", offsetOf(etAudioOffset, AUDIO_OFFSET_RANGE))
            .putInt("video_offset", offsetOf(etVideoOffset, VIDEO_OFFSET_RANGE))
            .putString("touch_mode", TOUCH_MODE_VALUES.getOrElse(spTouchMode.selectedItemPosition) { "auto" })
            .putString("audio_driver", AUDIO_DRIVER_VALUES.getOrElse(spAudioDriver.selectedItemPosition) { "auto" })
            .putBoolean("auto_launch", cbAutoLaunch.isChecked)
            .putBoolean("verbose", cbVerbose.isChecked)
            .putBoolean("perf", cbPerf.isChecked)
            .putBoolean("min_delay", cbMinDelay.isChecked)
            .apply()
        return prefs
    }

    private fun restoreDefaults() {
        val prefs = getSharedPreferences(PREFS_NAME, MODE_PRIVATE)
        prefs.edit().clear().apply()
        loadPrefsToUi(prefs)
        appendLog(Txt.s(R.string.log_defaults_restored))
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
            putExtra(GameActivity.EXTRA_BGA_SMOOTH, prefs.getString("bga_smooth", "0") ?: "0")
            putExtra(GameActivity.EXTRA_SUBPIXEL, prefs.getBoolean("subpixel", true))
            putExtra(GameActivity.EXTRA_CONFIRM, prefs.getString("confirm", "auto") ?: "auto")
            putExtra(GameActivity.EXTRA_FEVER, prefs.getString("fever", "respect") ?: "respect")
            putExtra(GameActivity.EXTRA_SPEED, prefs.getString("speed", "respect") ?: "respect")
            putExtra(GameActivity.EXTRA_SCORE, prefs.getString("score", "respect") ?: "respect")
            putExtra(GameActivity.EXTRA_BUTTONS, prefs.getString("buttons", "auto") ?: "auto")
            putExtra(GameActivity.EXTRA_TRIGGERS_2T, prefs.getString("triggers_2t", "stick") ?: "stick")
            putExtra(GameActivity.EXTRA_KEYMAP, Keymap.normalize(prefs.getString("keymap", "")))
            putExtra(GameActivity.EXTRA_UNLOCK, prefs.getBoolean("unlock", true))
            putExtra(GameActivity.EXTRA_UNLOCK_ITEMS, prefs.getBoolean("unlock_items", true))
            putExtra(GameActivity.EXTRA_AUDIO_LATENCY_MS, prefs.getInt("audio_latency_ms", 70).coerceIn(10, 500))
            putExtra(GameActivity.EXTRA_AUDIO_OFFSET, prefs.getInt("audio_offset", 0))
            putExtra(GameActivity.EXTRA_VIDEO_OFFSET, prefs.getInt("video_offset", 0))
            putExtra(GameActivity.EXTRA_TOUCH_MODE, prefs.getString("touch_mode", "auto") ?: "auto")
            putExtra(GameActivity.EXTRA_VERBOSE, prefs.getBoolean("verbose", false))
            putExtra(GameActivity.EXTRA_AUDIO_DRIVER, prefs.getString("audio_driver", "auto") ?: "auto")
            putExtra(GameActivity.EXTRA_PERF, prefs.getBoolean("perf", false))
            putExtra(GameActivity.EXTRA_MIN_DELAY, if (prefs.getBoolean("min_delay", false)) 1000 else 0)
        }
    }

    /** Share perf.log and renderer.log (whichever exist) through the system share sheet. */
    private fun exportPerfLogs() {
        val dir = LogShareProvider.logsDir(this)
        val names = LogShareProvider.SHARED_NAMES.filter { File(dir, it).isFile }
        if (names.isEmpty()) {
            appendLog(Txt.s(R.string.log_nothing_export))
            return
        }
        val uris = ArrayList<android.net.Uri>(names.map { LogShareProvider.uriFor(it) })
        val send = Intent(Intent.ACTION_SEND_MULTIPLE).apply {
            type = "text/plain"
            putParcelableArrayListExtra(Intent.EXTRA_STREAM, uris)
            putExtra(Intent.EXTRA_SUBJECT, Txt.s(R.string.export_subject))
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            clipData = android.content.ClipData.newRawUri("", uris[0]).also { cd ->
                uris.drop(1).forEach { cd.addItem(android.content.ClipData.Item(it)) }
            }
        }
        startActivity(Intent.createChooser(send, Txt.s(R.string.btn_export_perf)))
        appendLog(Txt.s(R.string.log_exporting, names.joinToString(", ")))
    }

    private fun detectLocalIso() {
        val extDir = getExternalFilesDir(null) ?: return
        val found = extDir.listFiles { f ->
            f.isFile && (
                f.name.endsWith(".iso", ignoreCase = true) ||
                    f.name.endsWith(".cso", ignoreCase = true) ||
                    f.name.endsWith(".zso", ignoreCase = true)
                )
        }?.sortedBy { it.name }?.firstOrNull()

        if (found != null) {
            selectedIso = IsoExtractor.IsoSourceSpec.LocalFile(found)
            tvIso.text = Txt.s(R.string.iso_auto, found.name, found.length() / (1024 * 1024))
            appendLog("Detected local disc image: ${found.absolutePath}")  // i18n-ok
            identifyIso()
        } else if (IsoExtractor.extractedEditions(filesDir).isNotEmpty()) {
            tvIso.text = Txt.s(R.string.iso_extracted, IsoExtractor.extractedEditions(filesDir).joinToString { Edition.label(it) })
        } else {
            tvIso.text = Txt.s(R.string.iso_none_hint, extDir.absolutePath)
        }
    }

    private fun initKitInBackground() {
        Thread {
            try {
                RecompPipeline.ensureKitExtracted(this, log = { appendLog(it) })
                runOnUiThread { refreshUiState() }
            } catch (t: Throwable) {
                appendLog("Kit init error: ${t.message}")  // i18n-ok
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
            tvIso.text = Txt.s(R.string.iso_saf, name)
            appendLog("Selected SAF URI: $name ($uri)")  // i18n-ok
            identifyIso()
            refreshUiState()
        } else if (requestCode == REQ_PICK_UPDATE && resultCode == RESULT_OK) {
            val uri = data?.data ?: return
            val iso = selectedIso
            val isoUpdate = selectedIsoEdition?.let { Edition.updateOf(it) }
            if (iso != null && isoUpdate != null) {         // the disc comes first: the update is checked against it and prepared after it
                Thread {
                    val msg = try {
                        val key = UpdateInstaller.peekEdition(this, uri)
                        if (key == isoUpdate.key) { pendingUpdate = uri; Txt.s(R.string.upd_recognized, Edition.label(key)) }
                        else Txt.s(R.string.upd_wrong, key, selectedIsoEdition ?: "")
                    } catch (e: Exception) { e.message ?: Txt.s(R.string.upd_invalid) }
                    runOnUiThread { appendLog(msg); setLogExpanded(true); refreshUiState() }
                }.start()
                return
            }
            if (UpdateInstaller.preparable(filesDir).isEmpty()) {
                appendLog(Txt.s(R.string.log_pick_disc_first))
                setLogExpanded(true)
                return
            }
            appendLog(Txt.s(R.string.log_upd_folder, uri.toString()))
            prepareWith(null, uri)
        }
    }

    /** Reads the edition of the chosen image in the background; a new image drops the update chosen for the previous one. */
    private fun identifyIso() {
        val iso = selectedIso
        pendingUpdate = null
        selectedIsoEdition = null
        if (iso == null) return
        Thread {
            val key = IsoExtractor.peekEdition(this, iso)
            runOnUiThread { if (selectedIso === iso) { selectedIsoEdition = key; refreshUiState() } }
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

    private fun startPrepare() {
        if (selectedIso == null && !ModuleState.sourceReady(this, edition)) {
            appendLog(Txt.s(R.string.log_pick_iso_first))
            setLogExpanded(true)
            return
        }
        prepareWith(selectedIso, pendingUpdate)
    }

    /** The disc image picked (its SFO says the edition) or, for an update, the folder with its PBOOT.PBP; none: what is already there. */
    private fun prepareWith(iso: IsoExtractor.IsoSourceSpec?, updateTree: Uri?) {
        requestNotificationPermission()
        savePref { putBoolean("tex_invite_pending", true) }        // the invite comes when the game is ready
        val current = edition
        val started = PrepareJob.start(this, PrepareJob.Kind.PREPARE) { ctx ->
            // a disc and an update chosen together: the base first, then the update, as one progress (half each)
            val n = (if (iso != null) 1 else 0) + (if (updateTree != null) 1 else 0)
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
        }
        if (!started) return
        setLogExpanded(true)
        refreshUiState()
    }

    private fun pickUpdate() {
        android.widget.Toast.makeText(this, Txt.s(R.string.toast_pick_pboot), android.widget.Toast.LENGTH_LONG).show()
        @Suppress("DEPRECATION")
        startActivityForResult(Intent(Intent.ACTION_OPEN_DOCUMENT_TREE), REQ_PICK_UPDATE)
    }

    /** Android 13+: the progress notification of the preparation is shown only with this permission (the work runs either way). */
    private fun requestNotificationPermission() {
        if (Build.VERSION.SDK_INT >= 33 &&
            checkSelfPermission(android.Manifest.permission.POST_NOTIFICATIONS) != android.content.pm.PackageManager.PERMISSION_GRANTED
        ) {
            requestPermissions(arrayOf(android.Manifest.permission.POST_NOTIFICATIONS), REQ_NOTIF_PERM)
        }
    }

    private fun startInstallModule() {
        val soFile = RecompPipeline.getBuiltGameSo(this, edition)
        if (!soFile.isFile) {
            appendLog(Txt.s(R.string.log_run_prepare_first))
            setLogExpanded(true)
            return
        }
        if (Build.VERSION.SDK_INT >= 26 && !packageManager.canRequestPackageInstalls()) {
            pendingInstallAfterPerm = true
            appendLog(Txt.s(R.string.log_grant_perm))
            setLogExpanded(true)
            val permIntent = Intent(
                Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                Uri.parse("package:$packageName")
            )
            @Suppress("DEPRECATION")
            startActivityForResult(permIntent, REQ_INSTALL_PERM)
            return
        }
        val started = PrepareJob.start(this, PrepareJob.Kind.INSTALL) { ctx ->
            val signedApk = GameModulePackager.buildAndSignModuleApk(ctx) { PrepareJob.log(it) }
            GameModulePackager.installModuleApk(ctx, signedApk) { PrepareJob.log(it) }
        }
        if (!started) return
        setLogExpanded(true)
        refreshUiState()
    }

    /** Builds the pack (dump + upscale), or processes the textures the game queued once a pack exists. */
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
            setLogExpanded(true)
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
        setLogExpanded(true)
        refreshUiState()
    }

    /** After the preparation, once the game is ready: the pack is optional, so ask (now or later) with the time. */
    private fun maybeInviteTexPack(ready: Boolean, avail: Boolean, built: Boolean) {
        val prefs = getSharedPreferences(PREFS_NAME, MODE_PRIVATE)
        if (!ready || !avail || PrepareJob.busy || texInviteShowing || !prefs.getBoolean("tex_invite_pending", false)) return
        prefs.edit().putBoolean("tex_invite_pending", false).apply()
        if (built) return
        texInviteShowing = true
        AlertDialog.Builder(this)
            .setTitle(Txt.s(R.string.invite_title))
            .setMessage(
                Txt.s(R.string.invite_body, TexPack.estimateMinutes(this))
            )
            .setPositiveButton(Txt.s(R.string.invite_now)) { _, _ -> selectTab(1); onTexBuildClicked() }
            .setNegativeButton(Txt.s(R.string.invite_later)) { _, _ -> selectTab(1) }
            .setOnDismissListener { texInviteShowing = false }
            .show()
    }

    private fun removeTexPack() {
        if (PrepareJob.busy) return
        TexPack.remove(this)
        appendLog(Txt.s(R.string.log_pack_removed))
        refreshUiState()
    }

    private fun launchGame() {
        val status = ModuleState.evaluate(this, edition)
        if (status.readiness != ReadinessState.READY) {
            appendLog(Txt.s(R.string.log_module_not_ready, status.readiness.toString()))
            refreshUiState()
            return
        }
        val prefs = persistAllUiToPrefs()
        gameLaunched = true
        startActivity(buildGameIntent(prefs))
    }

    /** The edition row: shown with two or more prepared editions; the update button: when a prepared disc has an update to take. */
    private fun refreshEditionPicker() {
        val prefs = getSharedPreferences(PREFS_NAME, MODE_PRIVATE)
        edition = prefs.getString("edition", edition)?.takeIf { Edition.get(it) != null } ?: Edition.DEFAULT
        val keys = ModuleState.preparedEditions(this)
        if (keys != pickerKeys) {
            pickerKeys = keys
            suppressPrefCallbacks = true
            spEdition.adapter = makeSpinnerAdapter(keys.map { Edition.label(it) })
            suppressPrefCallbacks = false
        }
        val idx = pickerKeys.indexOf(edition)
        if (idx >= 0 && spEdition.selectedItemPosition != idx) {
            suppressPrefCallbacks = true
            spEdition.setSelection(idx)
            suppressPrefCallbacks = false
        }
        (spEdition.parent as View).visibility = if (pickerKeys.size >= 2) View.VISIBLE else View.GONE
        val isoHasUpdate = selectedIso != null && selectedIsoEdition?.let { Edition.updateOf(it) } != null
        btnUpdate.visibility = if (isoHasUpdate || UpdateInstaller.preparable(filesDir).isNotEmpty()) View.VISIBLE else View.GONE
        styleActionButton(btnUpdate, Txt.s(R.string.btn_update), COLOR_CYAN, enabled = !PrepareJob.busy)
    }

    private fun refreshUiState() {
        val busy = PrepareJob.busy
        refreshEditionPicker()
        // While preparing (minutes of extraction and compilation) the screen stays on, so the phone
        // does not sleep and throttle or pause the work.
        if (busy) window.addFlags(android.view.WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        else window.clearFlags(android.view.WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        val status = ModuleState.evaluate(this, edition)
        val krReady = status.readiness == ReadinessState.READY   // the pack is shared; the dump runs the game of the edition on screen
        val hasKit = File(filesDir, "kit/kit_manifest.json").isFile

        val abi = try {
            RecompPipeline.detectAbi(this).abi
        } catch (_: Throwable) {
            "unknown"
        }

        tvHeaderMeta.text = "v${BuildConfig.VERSION_NAME} • ABI: $abi • kit ${status.shortStamp}"  // i18n-ok

        tvStatus.text = buildString {
            append(Txt.s(R.string.st_kit, if (hasKit) "OK (${status.shortStamp})" else Txt.s(R.string.st_extracting)))
            append(" | " + Txt.s(R.string.st_disc, if (status.discReady) "OK" else Txt.s(R.string.st_absent)))
            append(" | .so: ${if (status.preparedSoExists) "OK" else Txt.s(R.string.st_absent)}")
            append(" | " + Txt.s(R.string.st_module, if (status.installedSoExists) "v${status.installedVersionCode}"
                else if (status.installedPackagePresent) Txt.s(R.string.st_incomplete) else Txt.s(R.string.st_not_installed)))
        }

        when (status.readiness) {
            ReadinessState.NEEDS_ISO -> {
                tvBanner.text = Txt.s(R.string.ban_pick)
                tvBanner.setTextColor(Color.parseColor("#FDE68A"))
                bannerContainer.background = makeAccentPanel(
                    COLOR_AMBER,
                    Color.parseColor("#CC1B150A"),
                    Color.parseColor("#665020")
                )
            }
            ReadinessState.NEEDS_PREPARE_FIRST -> {
                tvBanner.text = Txt.s(R.string.ban_extracted)
                tvBanner.setTextColor(COLOR_CYAN)
                bannerContainer.background = makeAccentPanel(
                    COLOR_CYAN,
                    Color.parseColor("#CC0A1926"),
                    Color.parseColor("#244E6B")
                )
            }
            ReadinessState.NEEDS_REPREPARE_LAUNCHER_UPDATED -> {
                tvBanner.text = Txt.s(R.string.ban_updated)
                tvBanner.setTextColor(Color.parseColor("#FFD1EC"))
                bannerContainer.background = makeAccentPanel(
                    COLOR_MAGENTA,
                    Color.parseColor("#CC260B1D"),
                    Color.parseColor("#8A245D")
                )
            }
            ReadinessState.NEEDS_INSTALL -> {
                tvBanner.text = Txt.s(R.string.ban_module_ready, status.targetVersionCode)
                tvBanner.setTextColor(COLOR_CYAN)
                bannerContainer.background = makeAccentPanel(
                    COLOR_CYAN,
                    Color.parseColor("#CC0A1926"),
                    Color.parseColor("#28668C")
                )
            }
            ReadinessState.READY -> {
                tvBanner.text = Txt.s(R.string.ban_ready, status.shortStamp)
                tvBanner.setTextColor(COLOR_LIME)
                bannerContainer.background = makeAccentPanel(
                    COLOR_GREEN,
                    Color.parseColor("#CC091D12"),
                    Color.parseColor("#1D6B3B")
                )
            }
        }

        val highlightPrepare = !busy && (
            status.readiness == ReadinessState.NEEDS_PREPARE_FIRST ||
                status.readiness == ReadinessState.NEEDS_REPREPARE_LAUNCHER_UPDATED
            )
        val highlightInstall = !busy && status.readiness == ReadinessState.NEEDS_INSTALL
        val playReady = !busy && status.readiness == ReadinessState.READY

        styleActionButton(
            btnPickIso,
            Txt.s(R.string.btn_pick_iso),
            COLOR_CYAN,
            enabled = !busy
        )

        val prepareBorder = when {
            busy -> COLOR_MAGENTA
            status.readiness == ReadinessState.NEEDS_REPREPARE_LAUNCHER_UPDATED -> COLOR_MAGENTA
            highlightPrepare -> COLOR_GREEN
            else -> COLOR_CYAN
        }
        styleActionButton(
            btnPrepare,
            if (busy) Txt.s(R.string.btn_cancel) else Txt.s(R.string.btn_prepare),
            prepareBorder,
            enabled = true
        )
        if (highlightPrepare && !busy) {
            btnPrepare.setTextColor(
                if (status.readiness == ReadinessState.NEEDS_REPREPARE_LAUNCHER_UPDATED) Color.parseColor("#FF8FD1")
                else COLOR_LIME
            )
        }

        val installEnabled = !busy &&
            status.preparedSoExists &&
            status.readiness != ReadinessState.NEEDS_ISO &&
            status.readiness != ReadinessState.NEEDS_REPREPARE_LAUNCHER_UPDATED
        styleActionButton(
            btnInstallModule,
            Txt.s(R.string.btn_install),
            if (highlightInstall) COLOR_LIME else COLOR_CYAN,
            enabled = installEnabled
        )
        if (highlightInstall) {
            btnInstallModule.setTextColor(COLOR_CYAN)
        }

        val texBusy = busy && PrepareJob.kind == PrepareJob.Kind.TEXPACK
        val texAvail = TexPack.available(this)
        val texBuilt = TexPack.isBuilt(this)
        val texQueue = TexPack.queueCount(this)
        val texConvert = if (texBuilt) TexPack.convertCount(this) else 0
        tvTexPack.text = when {
            !texAvail -> Txt.s(R.string.tex_na)
            texBusy -> Txt.s(R.string.tex_busy)
            texBuilt -> Txt.s(R.string.tex_built, TexPack.packCount(this)) +
                (if (texQueue > 0) " " + Txt.n(R.plurals.tex_queue_found, texQueue) else "") +
                (if (texConvert > 0) " " + Txt.s(R.string.tex_convert, texConvert) else "")
            else -> Txt.s(R.string.tex_not_built, TexPack.estimateMinutes(this))
        }
        styleActionButton(
            btnTexBuild,
            when {
                texBusy -> Txt.s(R.string.btn_cancel)
                texBuilt && texQueue > 0 -> Txt.n(R.plurals.btn_process_new, texQueue)
                texBuilt && texConvert > 0 -> Txt.s(R.string.btn_convert_pack, texConvert)
                texBuilt -> Txt.s(R.string.btn_pack_ready)
                else -> Txt.s(R.string.btn_build_pack_min, TexPack.estimateMinutes(this))
            },
            if (texBusy) COLOR_MAGENTA else COLOR_CYAN,
            enabled = texAvail && (texBusy || (!busy && (!texBuilt || texQueue > 0 || texConvert > 0) && krReady))
        )
        styleActionButton(btnTexRemove, Txt.s(R.string.btn_tex_remove), COLOR_PANEL_BORDER, enabled = !busy && (texBuilt || TexPack.packCount(this) > 0))

        maybeInviteTexPack(krReady, texAvail, texBuilt)

        btnPlay.text = Txt.s(R.string.play)
        btnPlay.isAllCaps = true
        btnPlay.typeface = boldItalicTypeface()
        btnPlay.textSize = 14f
        btnPlay.isEnabled = playReady
        btnPlay.background = makePlayButtonBg(playReady)
        btnPlay.setPadding(dp(12), dp(10), dp(12), dp(10))
        btnPlay.minHeight = dp(42)
        if (playReady) {
            btnPlay.setTextColor(Color.WHITE)
            btnPlay.setShadowLayer(4f, 0f, 1.5f, Color.argb(210, 0, 0, 0))
        } else {
            btnPlay.setTextColor(Color.parseColor("#54625A"))
            btnPlay.setShadowLayer(0f, 0f, 0f, 0)
        }
    }

    private fun appendLog(line: String) = PrepareJob.log(line)
}
