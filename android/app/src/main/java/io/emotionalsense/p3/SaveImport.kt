package io.emotionalsense.p3

import android.content.Context
import android.net.Uri
import android.provider.DocumentsContract
import java.io.File
import java.io.FileOutputStream
import java.io.IOException
import java.nio.file.Files
import java.nio.file.StandardCopyOption
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.concurrent.TimeUnit

/**
 * Bring a PSP or PPSSPP save folder (picked through the Storage Access Framework) into an edition.
 * Port of launcher/es_saveimport.py. The IOException message is ready to show; then nothing was changed.
 */
object SaveImport {
    private const val SAVE_SIZE = 15320L                  // a PSP's file is 16 bytes longer (the IV)
    private val NAMES = listOf("SD.BIN.psp", "SD.BIN")    // the first: set aside by the game itself, so it is the one wanted

    /** Returns the backup of the save that was replaced, if there was one. */
    fun run(ctx: Context, tree: Uri, edition: String): File? {
        val work = File(ctx.cacheDir, "save-import").apply { deleteRecursively(); mkdirs() }
        try {
            val docs = list(ctx, tree)
            val name = NAMES.firstOrNull { it in docs } ?: throw IOException(Txt.s(R.string.imp_no_save))
            val src = File(work, "in.bin")
            copy(ctx, docs.getValue(name), src)
            val sfo = docs["PARAM.SFO"]?.let { File(work, "in.sfo").also { f -> copy(ctx, it, f) } }
            val ed = Edition.ALL.first { it.key == edition }
            if (sfo != null) checkGame(sfo, ed)
            val plain = when {
                src.length() == SAVE_SIZE && name == "SD.BIN" -> src
                src.length() == SAVE_SIZE + 16 -> decrypt(ctx, work, sfo ?: throw IOException(Txt.s(R.string.imp_need_sfo)))
                else -> throw IOException(Txt.s(R.string.imp_bad_size))
            }
            if (plain.length() != SAVE_SIZE) throw IOException(Txt.s(R.string.imp_bad_size))
            return install(ctx.filesDir, ed, plain.readBytes())
        } finally {
            work.deleteRecursively()
        }
    }

    /** name -> document, of the files directly in the picked folder. */
    private fun list(ctx: Context, tree: Uri): Map<String, Uri> {
        val kids = DocumentsContract.buildChildDocumentsUriUsingTree(tree, DocumentsContract.getTreeDocumentId(tree))
        val out = HashMap<String, Uri>()
        ctx.contentResolver.query(
            kids, arrayOf(DocumentsContract.Document.COLUMN_DOCUMENT_ID, DocumentsContract.Document.COLUMN_DISPLAY_NAME),
            null, null, null
        )?.use { c ->
            while (c.moveToNext()) out[c.getString(1) ?: ""] = DocumentsContract.buildDocumentUriUsingTree(tree, c.getString(0))
        }
        return out
    }

    private fun copy(ctx: Context, from: Uri, to: File) {
        ctx.contentResolver.openInputStream(from)?.use { input ->
            to.outputStream().use { out ->
                val buf = ByteArray(1 shl 16)
                var total = 0
                while (true) {
                    val n = input.read(buf)
                    if (n <= 0) break
                    total += n
                    if (total > 1 shl 20) throw IOException(Txt.s(R.string.imp_bad_size))   // no save file is this big
                    out.write(buf, 0, n)
                }
            }
        } ?: throw IOException(Txt.s(R.string.imp_no_save))
    }

    private fun checkGame(sfo: File, ed: Edition.Ed) {
        val info = try { IsoExtractor.parseSfo(sfo.readBytes()) } catch (_: RuntimeException) { emptyMap<String, String>() }
        val folder = info["SAVEDATA_DIRECTORY"] ?: throw IOException(Txt.s(R.string.imp_bad_sfo))
        if (!folder.startsWith(ed.discId)) throw IOException(Txt.s(R.string.imp_other_game, info["TITLE"] ?: folder))
    }

    /** Editions share a disc id but not a key: every prepared executable goes to the tool, the MAC says which fits. */
    private fun decrypt(ctx: Context, work: File, sfo: File): File {
        val elfs = Edition.ALL.flatMap { e ->
            val module = File(Edition.dir(ctx.filesDir, e.key), "module")
            listOf(File(module, "eboot_dec.elf"), File(module, "eboot.elf"))
        }.filter { it.isFile }
        if (elfs.isEmpty()) throw IOException(Txt.s(R.string.imp_prepare_first))
        val lib = File(ctx.applicationInfo.nativeLibraryDir)
        val out = File(work, "out.bin")
        val cmd = mutableListOf(File(lib, "libpspdecrypt.so").absolutePath, "--savedata", "in.bin", "--sfo", sfo.name, "-o", out.name)
        elfs.forEach { cmd += "--elf"; cmd += it.absolutePath }
        val pb = ProcessBuilder(cmd).directory(work).redirectErrorStream(true).redirectOutput(File(work, "tool.log"))
        pb.environment()["LD_LIBRARY_PATH"] = lib.absolutePath
        val proc = pb.start()
        if (!proc.waitFor(60, TimeUnit.SECONDS)) {
            proc.destroyForcibly()
            throw IOException(Txt.s(R.string.imp_failed, "timeout"))
        }
        when (val rc = proc.exitValue()) {
            0 -> return out
            2 -> throw IOException(Txt.s(R.string.imp_bad_sfo))
            3 -> throw IOException(Txt.s(R.string.imp_no_key))
            4 -> throw IOException(Txt.s(R.string.imp_bad_mac))
            5 -> throw IOException(Txt.s(R.string.imp_bad_size))
            else -> throw IOException(Txt.s(R.string.imp_failed, "pspdecrypt $rc"))
        }
    }

    fun current(root: File, edition: String): File {
        val ed = Edition.ALL.first { it.key == edition }
        return File(UpdateInstaller.saveDir(Edition.dir(root, edition), ed.discId), "SD.BIN")
    }

    /** Back up, write beside, rename over. */
    private fun install(root: File, ed: Edition.Ed, plain: ByteArray): File? {
        val edata = Edition.dir(root, ed.key)
        val target = current(root, ed.key)
        target.parentFile!!.mkdirs()
        var backup: File? = null
        if (target.isFile) {
            val bk = File(edata, "save-backups").apply { mkdirs() }
            val stamp = SimpleDateFormat("yyyyMMdd-HHmmss", Locale.US).format(Date())
            var dst = File(bk, "SD-$stamp.BIN")
            var n = 1
            while (dst.exists()) dst = File(bk, "SD-$stamp-${++n}.BIN")
            target.copyTo(dst)
            val scores = File(edata, "es_scores.json")
            if (scores.isFile) scores.copyTo(File(bk, dst.name.replace("SD-", "ES-scores-").replace(".BIN", ".json")), overwrite = true)
            backup = dst
        }
        val tmp = File(target.parentFile, "SD.BIN.import")
        try {
            FileOutputStream(tmp).use { it.write(plain); it.fd.sync() }
            Files.move(tmp.toPath(), target.toPath(), StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING)
        } finally {
            tmp.delete()
        }
        return backup
    }
}
