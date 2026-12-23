package io.emotionalsense.p3

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.PackageInstaller
import android.os.Build
import android.os.Handler
import android.os.Looper
import java.util.concurrent.atomic.AtomicBoolean

/**
 * The launcher's long work (prepare: extract, recompile, compile; install: package, sign, install), held by
 * the process and not by an activity: a rotated or rebuilt LauncherActivity finds the job, its log and its
 * progress here and attaches to it. While a job runs, PrepareService keeps the process in the foreground.
 */
object PrepareJob {
    enum class Kind { PREPARE, INSTALL, TEXPACK }

    interface Listener {
        fun onLog(line: String)
        fun onProgress(frac: Float, label: String)
        fun onFinished()
    }

    private const val LOG_MAX = 4000

    private val main = Handler(Looper.getMainLooper())
    private val logLines = ArrayDeque<String>()
    private var listener: Listener? = null
    private var installReceiverRegistered = false

    @Volatile var kind: Kind? = null
        private set
    val busy: Boolean get() = kind != null
    val cancelRequested = AtomicBoolean(false)
    /** Why the last module install failed, for the banner; null once a new job starts. */
    @Volatile var installError: String? = null
        private set
    @Volatile var progressFrac = 0f
        private set
    @Volatile var progressLabel = ""
        private set

    /** The listener gets every later event on the main thread. Returns the log so far. */
    fun attach(l: Listener): List<String> {
        listener = l
        return synchronized(logLines) { logLines.toList() }
    }

    fun detach(l: Listener) {
        if (listener === l) listener = null
    }

    fun log(line: String) {
        android.util.Log.i("EmotionalSenseLauncher", line)
        synchronized(logLines) {
            logLines.addLast(line)
            while (logLines.size > LOG_MAX) logLines.removeFirst()
        }
        main.post { listener?.onLog(line) }
    }

    fun progress(context: Context, frac: Float, label: String) {
        progressFrac = frac.coerceIn(0f, 1f)
        progressLabel = label
        main.post { listener?.onProgress(progressFrac, label) }
        PrepareService.update(context, progressFrac, label)
    }

    /**
     * Runs `work` on its own thread as the one job of this kind. A PREPARE or TEXPACK job ends when `work` returns; an
     * INSTALL job ends when the installer reports (or `work` throws). False when a job already runs.
     */
    @Synchronized
    fun start(context: Context, k: Kind, work: (Context) -> Unit): Boolean {
        if (kind != null) return false
        val app = context.applicationContext
        kind = k
        cancelRequested.set(false)
        installError = null
        // negative: nothing to measure (the installer reports no steps), the screen shows a moving bar
        progressFrac = if (k == Kind.INSTALL) -1f else 0f
        progressLabel = if (k == Kind.INSTALL) Txt.s(R.string.notif_install) else ""
        val frac = progressFrac
        val label = progressLabel
        main.post { listener?.onProgress(frac, label) }    // drop the last job's 100 % from the screen
        if (k == Kind.INSTALL) registerInstallReceiver(app)
        PrepareService.start(app)
        Thread {
            var failed = false
            try {
                work(app)
            } catch (t: Throwable) {
                failed = true
                if (k == Kind.INSTALL) installError = t.message
                log(if (k == Kind.INSTALL) "Install error: ${t.message}" else if (t is TexPack.Cancelled) Txt.s(R.string.log_cancelled) else "ERROR: ${t.message}")
                t.printStackTrace()
            } finally {
                if (k != Kind.INSTALL || failed) finish(app)
            }
        }.start()
        return true
    }

    @Synchronized
    private fun finish(app: Context) {
        if (kind == null) return
        kind = null
        PrepareService.stop(app)
        main.post { listener?.onFinished() }
    }

    private fun registerInstallReceiver(app: Context) {
        if (installReceiverRegistered) return
        val filter = IntentFilter(GameModulePackager.ACTION_INSTALL_RESULT)
        if (Build.VERSION.SDK_INT >= 33) {
            app.registerReceiver(installReceiver, filter, Context.RECEIVER_NOT_EXPORTED)
        } else {
            @Suppress("UnspecifiedRegisterReceiverFlag")
            app.registerReceiver(installReceiver, filter)
        }
        installReceiverRegistered = true
    }

    private val installReceiver = object : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) {
            val status = intent.getIntExtra(PackageInstaller.EXTRA_STATUS, PackageInstaller.STATUS_FAILURE)
            val msg = intent.getStringExtra(PackageInstaller.EXTRA_STATUS_MESSAGE) ?: ""
            when (status) {
                PackageInstaller.STATUS_PENDING_USER_ACTION -> {
                    @Suppress("DEPRECATION")
                    val confirmIntent = if (Build.VERSION.SDK_INT >= 33) {
                        intent.getParcelableExtra(Intent.EXTRA_INTENT, Intent::class.java)
                    } else {
                        intent.getParcelableExtra(Intent.EXTRA_INTENT)
                    }
                    if (confirmIntent != null) {
                        confirmIntent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                        context.startActivity(confirmIntent)
                    }
                }
                PackageInstaller.STATUS_SUCCESS -> {
                    GameModulePackager.markModuleInstalled(context)
                    log("Game module installed successfully!")
                    finish(context.applicationContext)
                }
                else -> {
                    log("Module install failed (status=$status): $msg")
                    // the user's own "Cancel" needs no error on screen
                    if (status != PackageInstaller.STATUS_FAILURE_ABORTED) installError = msg.ifEmpty { "status $status" }
                    finish(context.applicationContext)
                }
            }
        }
    }
}
