package io.emotionalsense.p3

import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.pm.PackageInstaller
import android.os.Build
import android.widget.Toast
import org.json.JSONObject
import java.io.File
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest

/**
 * The program's own update checker (round 52; the PC twin is launcher/es_appupdate.py). Not the game's updates.
 * Looks at the latest final GitHub release (never a -rc) at most once a day, in a thread, silently on any error;
 * downloads the `-android-arm64.apk` only when the player taps Update, checks its sha256 against the release's
 * SHA256SUMS and installs it with a PackageInstaller session (the system asks the player to confirm).
 */
object AppUpdate {
    private const val API = "https://api.github.com/repos/burnermanx/emotionalsense-p3/releases/latest"
    private const val DAY_MS = 24L * 3600 * 1000
    const val ACTION_RESULT = "io.emotionalsense.p3.ACTION_APP_UPDATE"
    private const val PRODUCT = "EmotionalSense-P3"
    /** 0.4.0 of "0.4.0-rc1": the number only, as on the PC. */
    val current: String get() = BuildConfig.VERSION_NAME.substringBefore('-').substringBefore('+')
    @Volatile var announcedThisRun = false

    /** (major, minor, patch) of "0.4.0" / "v0.4.0"; null for anything else (a -rc included). */
    fun parseVersion(s: String): List<Int>? {
        val m = Regex("^v?(\\d+)\\.(\\d+)\\.(\\d+)$").matchEntire(s.trim()) ?: return null
        return m.groupValues.drop(1).map { it.toInt() }
    }

    fun isNewer(candidate: String, current: String): Boolean {
        val a = parseVersion(candidate) ?: return false
        val b = parseVersion(current) ?: return false
        for (i in 0..2) if (a[i] != b[i]) return a[i] > b[i]
        return false
    }

    /** "<hex>  <name>" lines of SHA256SUMS -> name to hex. */
    fun parseSums(text: String): Map<String, String> =
        text.lines().mapNotNull { Regex("^([0-9a-fA-F]{64}) [ *](.+)$").matchEntire(it.trim('\r', '\n'))?.let { m -> m.groupValues[2].trim() to m.groupValues[1].lowercase() } }.toMap()

    /** The release page's top: the lines for players, without the heading and the footer links. */
    fun playerNotes(body: String): String =
        body.replace("\r", "").lines().takeWhile { !it.startsWith("As always") && !it.startsWith("**Which file") && !it.startsWith("**The full") }
            .filter { !it.startsWith("#") }.joinToString("\n").trim()

    class Info(val version: String, val notes: String, val url: String, val sha256: String)

    fun enabled(ctx: Context): Boolean =
        (ctx.getSharedPreferences(LauncherActivity.PREFS_NAME, Context.MODE_PRIVATE).getString("app_update_check", "on") ?: "on") != "off"

    /** The cached update that is still newer than this app and not the one the player skipped. */
    fun pending(ctx: Context): Info? {
        val p = ctx.getSharedPreferences(LauncherActivity.PREFS_NAME, Context.MODE_PRIVATE)
        val o = runCatching { JSONObject(p.getString("app_update_info", "") ?: "") }.getOrNull() ?: return null
        val v = o.optString("version")
        if (!isNewer(v, current) || p.getString("app_update_skipped", "") == v) return null
        return Info(v, o.optString("notes"), o.optString("url"), o.optString("sha256"))
    }

    /** Once per version: the launcher opens (instead of the game) to announce it. */
    fun announce(ctx: Context): Boolean {
        val p = ctx.getSharedPreferences(LauncherActivity.PREFS_NAME, Context.MODE_PRIVATE)
        val v = pending(ctx)?.version ?: return false
        if (p.getString("app_update_shown", "") == v) return false
        p.edit().putString("app_update_shown", v).apply()
        return true
    }

    fun skip(ctx: Context, version: String) =
        ctx.getSharedPreferences(LauncherActivity.PREFS_NAME, Context.MODE_PRIVATE).edit().putString("app_update_skipped", version).apply()

    private fun get(url: String): ByteArray {
        val c = URL(url).openConnection() as HttpURLConnection
        c.connectTimeout = 5000; c.readTimeout = 5000
        c.setRequestProperty("User-Agent", "EmotionalSense-P3-launcher")
        return c.inputStream.use { it.readBytes() }
    }

    /** In a thread, at most once a day, silent on errors: refreshes the cached answer. `onDone` runs there when there is an update to offer. */
    fun checkAsync(ctx: Context, onDone: (Info) -> Unit) {
        val app = ctx.applicationContext
        val p = app.getSharedPreferences(LauncherActivity.PREFS_NAME, Context.MODE_PRIVATE)
        if (!enabled(app)) return
        if (System.currentTimeMillis() - p.getLong("app_update_last", 0) < DAY_MS) { pending(app)?.let(onDone); return }
        p.edit().putLong("app_update_last", System.currentTimeMillis()).apply()
        Thread {
            try {
                val rel = JSONObject(String(get(System.getenv("EMOTIONALSENSE_APP_UPDATE_URL") ?: API)))
                var cache = ""
                val ver = rel.optString("tag_name").trimStart('v')
                if (!rel.optBoolean("draft") && !rel.optBoolean("prerelease") && isNewer(ver, current)) {
                    val assets = rel.getJSONArray("assets")
                    val urls = (0 until assets.length()).associate { assets.getJSONObject(it).getString("name") to assets.getJSONObject(it).getString("browser_download_url") }
                    val name = "$PRODUCT-$ver-android-arm64.apk"
                    val sums = urls["SHA256SUMS"]?.let { parseSums(String(get(it))) }
                    val sha = sums?.get(name)
                    if (urls[name] != null && sha != null) {
                        cache = JSONObject().put("version", ver).put("notes", playerNotes(rel.optString("body")))
                            .put("url", urls[name]).put("sha256", sha).toString()
                    }
                }
                p.edit().putString("app_update_info", cache).apply()
                pending(app)?.let(onDone)
            } catch (t: Throwable) {
                PrepareJob.log("app update check failed: $t")
            }
        }.start()
    }

    class Cancelled : Exception()

    /** Downloads into cacheDir and refuses a file whose sha256 differs. */
    fun download(ctx: Context, info: Info, progress: (Float) -> Unit, cancelled: () -> Boolean): File {
        val dir = File(ctx.cacheDir, "app-update").apply { deleteRecursively(); mkdirs() }
        val out = File(dir, "update.apk")
        val c = URL(info.url).openConnection() as HttpURLConnection
        c.connectTimeout = 10000; c.readTimeout = 20000
        c.setRequestProperty("User-Agent", "EmotionalSense-P3-launcher")
        val md = MessageDigest.getInstance("SHA-256")
        val total = c.contentLengthLong
        var got = 0L
        c.inputStream.use { inp -> out.outputStream().use { o ->
            val buf = ByteArray(1 shl 16)
            while (true) {
                val n = inp.read(buf); if (n < 0) break
                if (cancelled()) { out.delete(); throw Cancelled() }
                o.write(buf, 0, n); md.update(buf, 0, n); got += n
                if (total > 0) progress(got.toFloat() / total)
            }
        } }
        val hex = md.digest().joinToString("") { "%02x".format(it) }
        if (hex != info.sha256) { out.delete(); throw IllegalStateException("the file does not match the release's sha256") }
        return out
    }

    /** A PackageInstaller session replacing this app; the system shows its own confirmation (AppUpdateReceiver). */
    fun install(ctx: Context, apk: File) {
        val installer = ctx.packageManager.packageInstaller
        val params = PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL).apply {
            setAppPackageName(ctx.packageName); setSize(apk.length())
        }
        val id = installer.createSession(params)
        val session = installer.openSession(id)
        try {
            session.openWrite("update.apk", 0, apk.length()).use { o -> apk.inputStream().use { it.copyTo(o, 65536) }; session.fsync(o) }
            val intent = Intent(ACTION_RESULT).setPackage(ctx.packageName)
            val pending = PendingIntent.getBroadcast(ctx, id, intent, PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_MUTABLE)
            session.commit(pending.intentSender)
        } catch (t: Throwable) {
            session.abandon(); throw t
        }
    }
}

/** The session's answers: ask the player (the system dialog), or say why it failed. Nothing is uninstalled. */
class AppUpdateReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        when (val status = intent.getIntExtra(PackageInstaller.EXTRA_STATUS, PackageInstaller.STATUS_FAILURE)) {
            PackageInstaller.STATUS_PENDING_USER_ACTION -> {
                @Suppress("DEPRECATION")
                val confirm = if (Build.VERSION.SDK_INT >= 33) intent.getParcelableExtra(Intent.EXTRA_INTENT, Intent::class.java)
                              else intent.getParcelableExtra(Intent.EXTRA_INTENT)
                confirm?.let { it.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK); context.startActivity(it) }
            }
            PackageInstaller.STATUS_SUCCESS -> {}
            else -> {
                val msg = if (status == PackageInstaller.STATUS_FAILURE_CONFLICT || status == PackageInstaller.STATUS_FAILURE_INCOMPATIBLE)
                    "A versão instalada não veio do release oficial (assinatura diferente): a atualização não pode ser instalada por cima. Nada foi desinstalado."
                else "A atualização falhou: ${intent.getStringExtra(PackageInstaller.EXTRA_STATUS_MESSAGE) ?: status}"
                Toast.makeText(context, msg, Toast.LENGTH_LONG).show()
            }
        }
    }
}
