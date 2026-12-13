package io.emotionalsense.p3

import android.content.Context
import android.net.Uri
import android.provider.DocumentsContract
import java.io.File
import java.io.IOException
import java.io.RandomAccessFile
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/**
 * An update (PBOOT.PBP + DATA.TPA, the editions kr102 and us101) picked through the Storage Access Framework, as a folder.
 * Port of the update parts of launcher/es_prepare.py. The update never copies the disc: its edition points at the base
 * edition's disc (ES_DISC_EDITION in the host), and keeps only its own two files under <edition>/ms/PSP/GAME/<DISC_ID>/.
 */
object UpdateInstaller {
    private val PBP_PARTS = listOf("PARAM.SFO", "ICON0.PNG", "ICON1.PMF", "PIC0.PNG", "PIC1.PNG", "SND0.AT3", "DATA.PSP", "DATA.PSAR")

    class Found(val pboot: Uri, val tpa: Uri, val discId: String)

    private class Child(val docId: String, val name: String, val isDir: Boolean)

    private fun children(ctx: Context, tree: Uri, docId: String): List<Child> {
        val uri = DocumentsContract.buildChildDocumentsUriUsingTree(tree, docId)
        val out = ArrayList<Child>()
        ctx.contentResolver.query(
            uri,
            arrayOf(DocumentsContract.Document.COLUMN_DOCUMENT_ID, DocumentsContract.Document.COLUMN_DISPLAY_NAME, DocumentsContract.Document.COLUMN_MIME_TYPE),
            null, null, null
        )?.use { c ->
            while (c.moveToNext()) {
                out.add(Child(c.getString(0), c.getString(1) ?: "", c.getString(2) == DocumentsContract.Document.MIME_TYPE_DIR))
            }
        }
        return out
    }

    private fun rootName(ctx: Context, tree: Uri, docId: String): String =
        ctx.contentResolver.query(
            DocumentsContract.buildDocumentUriUsingTree(tree, docId),
            arrayOf(DocumentsContract.Document.COLUMN_DISPLAY_NAME), null, null, null
        )?.use { if (it.moveToFirst()) it.getString(0) else null } ?: ""

    /** The PBOOT.PBP (and the DATA.TPA beside it) inside the picked folder, at any depth up to 6, in a folder named like a disc id. */
    fun find(ctx: Context, tree: Uri): Found {
        val rootId = DocumentsContract.getTreeDocumentId(tree)
        // breadth first: (docId, name of the folder, depth)
        val queue = ArrayDeque<Triple<String, String, Int>>()
        queue.add(Triple(rootId, rootName(ctx, tree, rootId), 0))
        while (queue.isNotEmpty()) {
            val (id, name, depth) = queue.removeFirst()
            val kids = children(ctx, tree, id)
            val pb = kids.firstOrNull { !it.isDir && it.name.equals("PBOOT.PBP", ignoreCase = true) }
            if (pb != null && name in Edition.DISC_IDS) {
                val tpa = kids.firstOrNull { !it.isDir && it.name.equals("DATA.TPA", ignoreCase = true) }
                    ?: throw IOException("DATA.TPA not found beside PBOOT.PBP")
                return Found(
                    DocumentsContract.buildDocumentUriUsingTree(tree, pb.docId),
                    DocumentsContract.buildDocumentUriUsingTree(tree, tpa.docId), name
                )
            }
            if (depth < 6) for (k in kids) if (k.isDir) queue.add(Triple(k.docId, k.name, depth + 1))
        }
        throw IOException("No PBOOT.PBP (with its DATA.TPA) of an update was found there.")
    }

    /** One named part of a PBP ("\0PBP", version, eight offsets). */
    fun readPbpPart(pbp: File, name: String): ByteArray {
        RandomAccessFile(pbp, "r").use { f ->
            val len = f.length()
            val h = ByteArray(40)
            if (len < 40 || f.read(h) != 40 || h[0] != 0.toByte() || h[1] != 'P'.code.toByte() || h[2] != 'B'.code.toByte() || h[3] != 'P'.code.toByte()) {
                throw IOException("That update file (PBOOT.PBP) is not valid.")
            }
            val bb = ByteBuffer.wrap(h).order(ByteOrder.LITTLE_ENDIAN)
            val offs = LongArray(9) { if (it < 8) bb.getInt(8 + 4 * it).toLong() and 0xFFFFFFFFL else len }
            if (offs.toList() != offs.sorted() || offs[8] > len) throw IOException("That update file (PBOOT.PBP) is not valid.")
            val i = PBP_PARTS.indexOf(name)
            val out = ByteArray((offs[i + 1] - offs[i]).toInt())
            f.seek(offs[i]); f.readFully(out)
            return out
        }
    }

    fun installedDir(edata: File, discId: String) = File(edata, "ms/PSP/GAME/$discId")

    /** (entry count, plausible) of a DATA.TPA's plain header: magic 0x0004C0DA, count in the high 16 bits of word 2, total + 12 == size. */
    fun tpaHeader(f: File): Pair<Int, Boolean> {
        RandomAccessFile(f, "r").use { r ->
            val h = ByteArray(12)
            if (r.length() < 12 || r.read(h) != 12) return 0 to false
            val bb = ByteBuffer.wrap(h).order(ByteOrder.LITTLE_ENDIAN)
            val magic = bb.getInt(0).toLong() and 0xFFFFFFFFL
            val count = (bb.getInt(4).toLong() and 0xFFFFFFFFL).toInt() ushr 16
            val total = bb.getInt(8).toLong() and 0xFFFFFFFFL
            return count to (magic == 0x0004C0DAL && count in 1..4095 && total + 12 == f.length())
        }
    }

    private fun tpaHashes(f: File, count: Int): Set<Int> {
        RandomAccessFile(f, "r").use { r ->
            val tb = ByteArray(16 * count)
            r.seek(12); r.readFully(tb)
            val bb = ByteBuffer.wrap(tb).order(ByteOrder.LITTLE_ENDIAN)
            return (0 until count).map { bb.getInt(16 * it) }.toSet()
        }
    }

    /** The base edition's disc is extracted (marker and the data container). */
    fun baseReady(root: File, e: Edition.Ed): Boolean {
        val d = Edition.dir(root, e.base!!)
        return File(d, ".extracted.json").isFile && File(d, "disc/PSP_GAME/INSDIR/DATA.TPA").isFile
    }

    /** The edition key of the update in the picked folder (its PBOOT.PBP's SFO), or an IOException; nothing is installed. */
    fun peekEdition(ctx: Context, tree: Uri): String {
        val found = find(ctx, tree)
        val tmp = File(ctx.cacheDir, "update-peek.pbp")
        try {
            copyUri(ctx, found.pboot, tmp, { false }) {}
            val sfo = IsoExtractor.parseSfo(readPbpPart(tmp, "PARAM.SFO"))
            val e = Edition.identify(sfo)
            if (e == null || !e.isUpdate) throw IOException("This update is not one the app knows (${Edition.describe(sfo)}). Supported: Korea 1.02 and USA 1.01.")
            return e.key
        } finally {
            tmp.delete()
        }
    }

    /** The updates the player can prepare now: their base disc is extracted. */
    fun preparable(root: File): List<String> =
        Edition.ALL.filter { it.isUpdate && baseReady(root, it) }.map { it.key }

    private fun copyUri(ctx: Context, from: Uri, to: File, cancelled: () -> Boolean, onBytes: (Long) -> Unit) {
        to.parentFile?.mkdirs()
        val tmp = File(to.parentFile, to.name + ".part")
        ctx.contentResolver.openInputStream(from)?.use { input ->
            tmp.outputStream().use { out ->
                val buf = ByteArray(1 shl 20)
                while (true) {
                    if (cancelled()) throw IOException("Cancelled")
                    val n = input.read(buf)
                    if (n <= 0) break
                    out.write(buf, 0, n)
                    onBytes(n.toLong())
                }
            }
        } ?: throw IOException("Cannot open ${to.name}")
        if (to.exists()) to.delete()
        if (!tmp.renameTo(to)) throw IOException("Failed to rename ${tmp.absolutePath}")
    }

    /**
     * Copies the two files of the update in the picked folder into <edition>/ms/PSP/GAME/<DISC_ID>/ and checks them: the
     * PBOOT.PBP's SFO names the edition (an update), its base disc is extracted, the DATA.TPA is a plausible one and shares
     * entries with the base disc's. Returns the edition key.
     */
    fun install(ctx: Context, tree: Uri, root: File, log: (String) -> Unit, progress: (Float, String) -> Unit, cancelled: () -> Boolean): String {
        val found = find(ctx, tree)
        val staging = File(ctx.cacheDir, "update-staging").apply { deleteRecursively(); mkdirs() }
        try {
            val pb = File(staging, "PBOOT.PBP")
            copyUri(ctx, found.pboot, pb, cancelled) {}
            val sfo = IsoExtractor.parseSfo(readPbpPart(pb, "PARAM.SFO"))
            val e = Edition.identify(sfo)
            if (e == null || !e.isUpdate) throw IOException("This update is not one the app knows (${Edition.describe(sfo)}). Supported: Korea 1.02 and USA 1.01.")
            if (!baseReady(root, e)) throw IOException("The ${e.key} update runs on the ${e.base} disc, which has to be prepared first.")
            log("update ${e.key}: ${Edition.describe(sfo)}")
            val tpa = File(staging, "DATA.TPA")
            val total = ctx.contentResolver.openAssetFileDescriptor(found.tpa, "r")?.use { it.length }?.coerceAtLeast(1L) ?: 1L
            var done = 0L
            copyUri(ctx, found.tpa, tpa, cancelled) { done += it; progress(done.toFloat() / total, "DATA.TPA") }
            val (count, ok) = tpaHeader(tpa)
            if (!ok) throw IOException("That update file (DATA.TPA) is not valid.")
            val disc = File(Edition.dir(root, e.base!!), "disc/PSP_GAME/INSDIR/DATA.TPA")
            if (disc.isFile) {
                val (dcount, dok) = tpaHeader(disc)
                if (dok && tpaHashes(tpa, count).intersect(tpaHashes(disc, dcount)).isEmpty()) {
                    throw IOException("That DATA.TPA does not match this game's data.")
                }
            }
            val dst = installedDir(Edition.dir(root, e.key), e.discId).apply { mkdirs() }
            for (name in listOf("PBOOT.PBP", "DATA.TPA")) {
                val to = File(dst, name)
                if (to.exists()) to.delete()
                if (!File(staging, name).renameTo(to)) File(staging, name).copyTo(to, overwrite = true)
            }
            File(Edition.dir(root, e.key), "ms").mkdirs()
            log("update files in ${dst.absolutePath} ($count data entries)")
            return e.key
        } finally {
            staging.deleteRecursively()
        }
    }

    /** The save folder is the bare game id; the old `<id><>` one is renamed once, only if the new one does not exist. */
    fun saveDir(edata: File, discId: String): File {
        val new = File(edata, "ms/PSP/SAVEDATA/$discId")
        val old = File(edata, "ms/PSP/SAVEDATA/$discId<>")
        if (old.isDirectory && !new.exists()) old.renameTo(new)
        return new
    }

    /**
     * The first preparation of an update: if its base has a save and the update has none, copy the save folder and the
     * Respect records (es_scores.json) over, after a backup of the base's own into <base>/save-backups/. Returns the new SD.BIN
     * or null (nothing to copy, or the update already has a save). Never overwrites.
     */
    fun copyBaseSave(root: File, e: Edition.Ed): File? {
        val base = Edition.dir(root, e.base ?: return null)
        val upd = Edition.dir(root, e.key)
        val src = saveDir(base, e.discId)
        val dst = saveDir(upd, e.discId)
        if (!File(src, "SD.BIN").isFile || File(dst, "SD.BIN").exists()) return null
        val bk = File(base, "save-backups").apply { mkdirs() }
        val stamp = SimpleDateFormat("yyyyMMdd-HHmmss", Locale.US).format(Date())
        File(src, "SD.BIN").copyTo(File(bk, "SD-$stamp.BIN"))
        val scores = File(base, "es_scores.json")
        if (scores.isFile) {
            scores.copyTo(File(bk, "ES-scores-$stamp.json"))
            val to = File(upd, "es_scores.json")
            if (!to.exists()) { upd.mkdirs(); scores.copyTo(to) }
        }
        src.copyRecursively(dst, overwrite = true)
        return File(dst, "SD.BIN")
    }
}
