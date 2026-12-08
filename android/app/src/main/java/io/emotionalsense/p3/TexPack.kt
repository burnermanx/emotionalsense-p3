package io.emotionalsense.p3

import android.app.ActivityManager
import android.content.Context
import android.content.Intent
import java.io.File
import java.io.IOException
import java.nio.file.Files

/**
 * AI high-resolution textures, made on the phone from the player's own disc (round 41d). Nothing here is in
 * the APK but code, the small model (realesr-animevideov3, BSD-3-Clause) and the upscaler:
 *   1. dump    the game runs the scripted routes of assets/dump-routes headless (GameActivity with the dump
 *              extras) on a scratch data folder, so the real save is never written; the textures it draws
 *              land in files/textures-dump/<route>
 *   2. upscale libes_texup.so (ncnn, CPU: it was faster than the Adreno 512's Vulkan) writes each texture 4x
 *              bigger into files/textures, the folder the game picks up by itself
 * With the pack on, GameActivity makes the game save the textures it used that the pack lacks into
 * files/texqueue; [processQueue] upscales those. Each step is resumable. The same model and recipe as the PC
 * launcher's default ("avideo4"), so a pack copied from a PC and one made here are the same kind.
 */
object TexPack {
    const val MARKER = ".es-complete"
    private const val MODEL = "realesr-animevideov3-x4"
    private const val GAME_PROCESS = "io.emotionalsense.p3:game"

    fun packDir(c: Context) = File(c.filesDir, "textures")
    fun queueDir(c: Context) = File(c.filesDir, "texqueue")
    private fun dumpRoot(c: Context, edition: String) =
        File(c.filesDir, if (edition == Edition.DEFAULT) "textures-dump" else "textures-dump-$edition")
    private fun toolsDir(c: Context) = File(c.filesDir, "tools")

    fun isBuilt(c: Context) = File(packDir(c), MARKER).isFile
    fun queueCount(c: Context) = queueDir(c).listFiles { f -> f.name.endsWith(".png") }?.size ?: 0
    /** Distinct textures in the pack: a key with a .png and an .estx counts once. */
    fun packCount(c: Context) = packDir(c).listFiles { f -> f.name.endsWith(".png") || f.name.endsWith(".estx") }
        ?.map { it.name.substringBefore('.') }?.toSet()?.size ?: 0

    /** The textures the button rules of any edition repaint (RGBA only), which stay PNG. Each edition's game writes its
     *  own glyph_keys.txt in its folder; the pack is shared, so this is the union. */
    private fun glyphKeys(c: Context): Set<String> =
        (listOf(File(c.filesDir, "glyph_keys.txt")) + (File(c.filesDir, "editions").listFiles()?.sortedBy { it.name }
            ?.map { File(it, "glyph_keys.txt") } ?: emptyList()))
            .filter { it.isFile }.flatMap { f -> f.readLines().map { it.trim() }.filter { it.isNotEmpty() } }.toSet()

    /** The union written to a file for es_texup's --keep (null when no edition has written one yet). */
    private fun glyphKeysFile(c: Context): File? {
        val keys = glyphKeys(c)
        if (keys.isEmpty()) return null
        return File(toolsDir(c), "glyph_keys_all.txt").also { it.parentFile?.mkdirs(); it.writeText(keys.sorted().joinToString("\n", postfix = "\n")) }
    }

    /** PNG files of the pack that [convert] would turn into ASTC .estx (a pack made before round 41g is all PNG). */
    fun convertCount(c: Context): Int {
        if (!available(c)) return 0
        val keep = glyphKeys(c)
        val pack = packDir(c)
        val png = pack.listFiles { f -> f.name.endsWith(".png") }
            ?.count { val k = it.name.substringBefore('.'); k !in keep && !File(pack, "$k.estx").exists() } ?: 0
        // BC7 files (a pack made on a PC and copied here): the phone cannot sample them, es_texup turns them into ASTC
        val bc7 = pack.listFiles { f -> f.name.endsWith(".estx") }?.count { f ->
            runCatching { f.inputStream().use { s -> val h = ByteArray(5); s.read(h) == 5 && h[4].toInt() == 1 && String(h, 0, 4) == "ESTX" } }
                .getOrDefault(false) } ?: 0
        return png + bc7
    }

    /** The upscaler and the model are in this build (an APK made without scripts/android_build_texup.sh lacks them). */
    fun available(c: Context): Boolean =
        File(c.applicationInfo.nativeLibraryDir, "libes_texup.so").canExecute() &&
            runCatching { c.assets.open("texup/$MODEL.param").close(); true }.getOrDefault(false)

    class Cancelled : IOException("Cancelled")

    // Measured on the Zenfone Max Pro M1 (8 cores, 13.7 GHz summed): the whole pack took BASE_MINUTES.
    private const val BASE_MINUTES = 52
    private const val BASE_GHZ = 13.7
    private const val PREF_LAST_BUILD_S = "tex_last_build_s"

    /** Minutes the whole pack should take on this phone: the last build here, else scaled from the measured one by CPU speed. */
    fun estimateMinutes(c: Context): Int {
        val last = c.getSharedPreferences("es_prefs", Context.MODE_PRIVATE).getLong(PREF_LAST_BUILD_S, 0L)
        if (last > 0) return maxOf(1, ((last + 59) / 60).toInt())
        var khz = 0L
        for (i in 0 until Runtime.getRuntime().availableProcessors()) {
            khz += runCatching { File("/sys/devices/system/cpu/cpu$i/cpufreq/cpuinfo_max_freq").readText().trim().toLong() }.getOrDefault(0L)
        }
        val ghz = khz / 1e6
        return if (ghz <= 0.0) BASE_MINUTES else (BASE_MINUTES * BASE_GHZ / ghz).toInt().coerceIn(5, 240)
    }

    // -- the model and the routes, copied out of the APK assets --------------------------------------------

    private fun copyAsset(c: Context, name: String, dest: File) {
        c.assets.open(name).use { input ->
            if (dest.isFile && dest.length() == input.available().toLong()) return
            dest.parentFile?.mkdirs()
            val part = File(dest.path + ".part")
            part.outputStream().use { input.copyTo(it) }
            part.renameTo(dest)
        }
    }

    private fun ensureModel(c: Context): Pair<File, File> {
        val dir = File(toolsDir(c), "texup")
        val param = File(dir, "$MODEL.param")
        val bin = File(dir, "$MODEL.bin")
        copyAsset(c, "texup/$MODEL.param", param)
        copyAsset(c, "texup/$MODEL.bin", bin)
        return param to bin
    }

    private fun ensureRoutes(c: Context): File {
        val dir = File(toolsDir(c), "dump-routes")
        for (n in c.assets.list("dump-routes") ?: emptyArray()) copyAsset(c, "dump-routes/$n", File(dir, n))
        return dir
    }

    private fun readRoutes(routes: File): List<Pair<String, Int>> =
        File(routes, "routes.txt").readLines().mapNotNull { ln ->
            val p = ln.substringBefore('#').trim().split(Regex("\\s+"))
            if (p.size == 2) p[0] to (p[1].toIntOrNull() ?: return@mapNotNull null) else null
        }

    // -- the dump -----------------------------------------------------------------------------------------

    /** Remove a scratch folder whose children include links to the real disc: links are unlinked, never followed. */
    private fun rmScratch(dir: File) {
        dir.listFiles()?.forEach { f ->
            if (Files.isSymbolicLink(f.toPath())) Files.delete(f.toPath()) else f.deleteRecursively()
        }
        dir.delete()
    }

    private fun hasSave(ms: File) = File(ms, "PSP/SAVEDATA").listFiles()?.any { File(it, "SD.BIN").isFile } == true

    /** A scratch data root laid out like the player's (`--data <scratch> --edition <key>`; an update edition runs on its
     *  base edition's disc, linked where the host looks for it, with its own PBOOT.PBP and DATA.TPA in ms). Returns the
     *  edition's folder inside it. */
    private fun makeScratch(c: Context, scratch: File, ms: File?, edition: String): File {
        rmScratch(scratch)
        scratch.mkdirs()
        val base = Edition.get(edition)?.base
        val src = Edition.dir(c.filesDir, edition)
        val dst = Edition.dir(scratch, edition).apply { mkdirs() }
        val discSrc = if (base != null) Edition.dir(c.filesDir, base) else src
        val discDst = if (base != null) Edition.dir(scratch, base).apply { mkdirs() } else dst
        if (File(discSrc, "disc").exists()) Files.createSymbolicLink(File(discDst, "disc").toPath(), File(discSrc, "disc").toPath())
        if (File(src, "module").exists()) Files.createSymbolicLink(File(dst, "module").toPath(), File(src, "module").toPath())
        for ((a, b) in listOf(src to dst, discSrc to discDst))
            File(a, "disc_lba.txt").takeIf { it.isFile }?.copyTo(File(b, "disc_lba.txt"), overwrite = true)
        if (ms != null && ms.exists()) ms.copyRecursively(File(dst, "ms"), overwrite = true) else File(dst, "ms").mkdirs()
        if (base != null) File(src, "ms/PSP/GAME").takeIf { it.isDirectory }?.copyRecursively(File(dst, "ms/PSP/GAME"), overwrite = true)
        return dst
    }

    private fun gameRunning(c: Context): Boolean =
        c.getSystemService(ActivityManager::class.java).runningAppProcesses?.any { it.processName == GAME_PROCESS } == true

    /** One route in a fresh game process; true when it ran to its end (false: timed out or cancelled). */
    private fun runRoute(c: Context, name: String, frames: Int, scratch: File, out: File, routes: File,
                         cancelled: () -> Boolean, log: (String) -> Unit, edition: String): Boolean {
        out.mkdirs()
        File(out, GameActivity.DUMP_FINISHED).delete()
        // the route's variant for this edition when it has one; the pokes name KR 1.00's scene machine pointer
        val script = File(routes, "${name}_$edition.script").takeIf { it.isFile } ?: File(routes, "$name.script")
        val poke = (File(routes, "$name.poke").takeIf { it.isFile }?.readText()?.trim() ?: "")
            .replace("0xC8B30", "0x%X".format(Edition.APP_PTR[edition] ?: 0xC8B30L))
        log("route $name ($frames frames)")
        c.startActivity(Intent(c, GameActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            .putExtra(GameActivity.EXTRA_EDITION, edition)
            .putExtra(GameActivity.EXTRA_DUMP_DATA, scratch.absolutePath)
            .putExtra(GameActivity.EXTRA_DUMP_OUT, out.absolutePath)
            .putExtra(GameActivity.EXTRA_DUMP_SCRIPT, script.absolutePath)
            .putExtra(GameActivity.EXTRA_DUMP_POKE, poke)
            .putExtra(GameActivity.EXTRA_DUMP_FRAMES, frames))
        val t0 = System.currentTimeMillis()
        var seen = false
        var finishAsked = false
        while (true) {
            Thread.sleep(500)
            val up = gameRunning(c)
            seen = seen || up
            if (File(out, GameActivity.DUMP_FINISHED).isFile) return true
            if (seen && !up) return true                                   // the process is gone: the route ended
            if (!seen && System.currentTimeMillis() - t0 > 60_000) {
                log("route $name: the game did not start")
                return false
            }
            if (cancelled() && !finishAsked) {
                finishAsked = true
                c.getSystemService(ActivityManager::class.java).appTasks.forEach { it.finishAndRemoveTask() }
            }
            if (cancelled() && System.currentTimeMillis() - t0 > 30_000 && !up) throw Cancelled()
            if (System.currentTimeMillis() - t0 > 900_000) {
                c.getSystemService(ActivityManager::class.java).appTasks.forEach { it.finishAndRemoveTask() }
                log("route $name: timed out")
                return false
            }
        }
    }

    /** The union of the routes' PNGs in out/all, one file per content key; -> how many. */
    private fun mergeDump(root: File, names: List<String>): Int {
        val all = File(root, "all").apply { mkdirs() }
        for (n in names) {
            File(root, n).listFiles { f -> f.name.endsWith(".png") }?.sorted()?.forEach { f ->
                val dst = File(all, f.name)
                if (!dst.exists()) {
                    try { Files.createLink(dst.toPath(), f.toPath()) } catch (_: Exception) { f.copyTo(dst) }
                }
            }
        }
        return all.listFiles { f -> f.name.endsWith(".png") }?.size ?: 0
    }

    private fun dump(c: Context, edition: String, progress: (Float) -> Unit, cancelled: () -> Boolean, log: (String) -> Unit): Int {
        val routesDir = ensureRoutes(c)
        val routes = readRoutes(routesDir)
        val root = dumpRoot(c, edition).apply { mkdirs() }
        val scratch = File(c.filesDir, "texdump-scratch")
        try {
            // The routes finish songs, which makes the game write the save: they run on a copy. With no save
            // yet the game would ask for a player name and block every route: a throwaway profile is made first.
            var ms: File? = File(Edition.dir(c.filesDir, edition), "ms")
            if (ms == null || !hasSave(ms)) {
                val prof = File(root, ".profile/ms")
                if (!hasSave(prof)) {
                    log("no save yet: registering a throwaway profile for the dump")
                    val s = makeScratch(c, scratch, null, edition)
                    runRoute(c, "profile", 2700, scratch, File(root, ".profile-out"), routesDir, cancelled, log, edition)
                    if (!hasSave(File(s, "ms"))) throw IOException("the game did not register a profile")
                    prof.parentFile?.mkdirs()
                    File(s, "ms").copyRecursively(prof, overwrite = true)
                }
                ms = prof
            }
            makeScratch(c, scratch, ms, edition)
            for ((i, r) in routes.withIndex()) {
                val (name, frames) = r
                progress(i.toFloat() / routes.size)
                val out = File(root, name)
                if (File(out, ".done").isFile) continue
                if (cancelled()) throw Cancelled()
                out.deleteRecursively()
                runRoute(c, name, frames, scratch, out, routesDir, cancelled, log, edition)
                // a route that ended by itself is done; a cancelled one is redone next time
                if (cancelled()) throw Cancelled()
                File(out, ".done").writeText("ok\n")
            }
            progress(1f)
        } finally {
            rmScratch(scratch)
        }
        return mergeDump(root, routes.map { it.first })
    }

    // -- the upscaling --------------------------------------------------------------------------------------

    /** Every PNG of [src] the pack lacks, through es_texup; -> (done, failed). Resumable and cancellable. */
    private fun upscale(c: Context, src: File, progress: (Float, String) -> Unit, cancelled: () -> Boolean,
                        log: (String) -> Unit): Pair<Int, Int> {
        val (param, bin) = ensureModel(c)
        val lib = File(c.applicationInfo.nativeLibraryDir)
        val pack = packDir(c).apply { mkdirs() }
        File(pack, MARKER).delete()
        val cmd = mutableListOf(File(lib, "libes_texup.so").absolutePath, param.absolutePath, bin.absolutePath,
            src.absolutePath, pack.absolutePath, "4", "--astc")          // ASTC 4x4 .estx: loaded without decoding, a quarter of the memory
        glyphKeysFile(c)?.let { cmd += listOf("--keep", it.absolutePath) }
        val pb = ProcessBuilder(cmd)
        pb.environment()["LD_LIBRARY_PATH"] = lib.absolutePath
        pb.redirectErrorStream(true)
        val proc = pb.start()
        val total = (src.listFiles { f -> f.name.endsWith(".png") }
            ?.count { !File(pack, it.name).exists() && !File(pack, it.name.removeSuffix(".png") + ".estx").exists() } ?: 0)
        var done = 0
        var failed = 0
        proc.inputStream.bufferedReader().use { r ->
            while (true) {
                if (cancelled()) { proc.destroyForcibly(); proc.waitFor(); throw Cancelled() }
                val line = r.readLine() ?: break
                when {
                    line.startsWith("FAIL ") -> { failed++; log(line) }
                    line.startsWith("END ") -> {}
                    else -> {
                        done++
                        progress(done.toFloat() / maxOf(total, 1), Txt.s(R.string.pl_tex_up, done, total))
                    }
                }
            }
        }
        val rc = proc.waitFor()
        if (rc != 0 && rc != 1) throw IOException("es_texup failed with exit code $rc")
        pack.listFiles { f -> f.name.endsWith(".part") }?.forEach { it.delete() }
        return done to failed
    }

    /** A pack of PNG files (made before round 41g, or by a PC) into ASTC .estx, in place: the PNG goes once its
     *  replacement is written. Not done by itself: the player presses the button. -> how many were converted. */
    fun convert(c: Context, progress: (Float, String) -> Unit, cancelled: () -> Boolean, log: (String) -> Unit): Int {
        if (!available(c)) throw IOException("this build has no texture tool")
        val total = convertCount(c)
        if (total == 0) return 0
        val lib = File(c.applicationInfo.nativeLibraryDir)
        val pack = packDir(c)
        val cmd = mutableListOf(File(lib, "libes_texup.so").absolutePath, "--compress", pack.absolutePath)
        glyphKeysFile(c)?.let { cmd += listOf("--keep", it.absolutePath) }
        val pb = ProcessBuilder(cmd)
        pb.environment()["LD_LIBRARY_PATH"] = lib.absolutePath
        pb.redirectErrorStream(true)
        val proc = pb.start()
        var done = 0
        var failed = 0
        proc.inputStream.bufferedReader().use { r ->
            while (true) {
                if (cancelled()) { proc.destroyForcibly(); proc.waitFor(); throw Cancelled() }
                val line = r.readLine() ?: break
                when {
                    line.startsWith("FAIL ") -> { failed++; log(line) }
                    line.startsWith("END ") -> {}
                    else -> { done++; progress(done.toFloat() / total, Txt.s(R.string.pl_tex_conv, done, total)) }
                }
            }
        }
        val rc = proc.waitFor()
        pack.listFiles { f -> f.name.endsWith(".part") }?.forEach { it.delete() }
        if (rc != 0 && rc != 1) throw IOException("es_texup failed with exit code $rc")
        if (failed > 0) throw IOException("$failed textures could not be converted")
        if (File(pack, MARKER).isFile) File(pack, MARKER).writeText("{\"textures\": ${packCount(c)}, \"model\": \"avideo4\"}\n")
        progress(1f, Txt.s(R.string.pl_ready))
        return done
    }

    private fun mark(c: Context, failed: Int) {
        if (failed > 0) throw IOException("$failed textures could not be upscaled")
        File(packDir(c), MARKER).writeText("{\"textures\": ${packCount(c)}, \"model\": \"avideo4\"}\n")
    }

    /** The whole pack: dump the routes with the game of [edition], upscale. Resumable; the queue is left alone. */
    fun build(c: Context, edition: String, progress: (Float, String) -> Unit, cancelled: () -> Boolean, log: (String) -> Unit): Int {
        if (!available(c)) throw IOException("this build has no texture upscaler")
        val t0 = System.currentTimeMillis()
        val fresh = dumpRoot(c, edition).listFiles()?.none { File(it, ".done").isFile } != false      // a resumed run would time only its tail
        progress(0f, Txt.s(R.string.pl_tex_dump))
        val n = dump(c, edition, { progress(0.85f * it, Txt.s(R.string.pl_tex_dump)) }, cancelled, log)
        if (n == 0) throw IOException("the game produced no textures (is there a Vulkan device?)")
        log("$n textures collected in ${(System.currentTimeMillis() - t0) / 1000} s")
        val t1 = System.currentTimeMillis()
        val (done, failed) = upscale(c, File(dumpRoot(c, edition), "all"), { f, l -> progress(0.85f + 0.15f * f, l) }, cancelled, log)
        mark(c, failed)
        log("$done textures upscaled in ${(System.currentTimeMillis() - t1) / 1000} s; whole pack ${(System.currentTimeMillis() - t0) / 1000} s")
        progress(1f, Txt.s(R.string.pl_ready))
        if (fresh) c.getSharedPreferences("es_prefs", Context.MODE_PRIVATE).edit()
            .putLong(PREF_LAST_BUILD_S, (System.currentTimeMillis() - t0) / 1000).apply()
        return packCount(c)
    }

    /** The textures the game queued (files/texqueue) into the pack, then empty the queue. */
    fun processQueue(c: Context, progress: (Float, String) -> Unit, cancelled: () -> Boolean, log: (String) -> Unit): Int {
        if (!available(c)) throw IOException("this build has no texture upscaler")
        if (queueCount(c) == 0) return 0
        val (done, failed) = upscale(c, queueDir(c), progress, cancelled, log)
        mark(c, failed)
        queueDir(c).listFiles { f -> f.name.endsWith(".png") }?.forEach {
            if (File(packDir(c), it.name).isFile || File(packDir(c), it.name.removeSuffix(".png") + ".estx").isFile) it.delete()
        }
        progress(1f, Txt.s(R.string.pl_ready))
        return done
    }

    fun remove(c: Context) {
        packDir(c).deleteRecursively()
        queueDir(c).deleteRecursively()
    }
}
