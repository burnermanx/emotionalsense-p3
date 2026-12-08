package io.emotionalsense.p3

import java.io.File

/**
 * Which edition of the game a disc (or an update) is, and where its data lives. A port of launcher/es_edition.py:
 * the same keys, the same SFO triples and the same sha256 of the module `pspdecrypt` writes. The hashes only
 * identify a build, like the DISC_ID does; they are not game content. tests: launcher/tests/test_android_edition.py
 * compares this table with the Python one.
 */
object Edition {
    const val DEFAULT = "kr100"

    data class Ed(
        val key: String, val discId: String, val discVersion: String, val appVer: String,
        val sha256: String, val base: String? = null   // an update (PBOOT.PBP): the edition whose disc it runs on
    ) {
        val isUpdate: Boolean get() = base != null
    }

    val ALL = listOf(
        Ed("kr100", "ULKS46236", "1.08", "01.00", "f5d44838f7a18e3b1685cc9f08104ce3c47b3d744e97a729fc8b411417a61f00"),
        Ed("kr102", "ULKS46236", "1.01", "01.02", "c53324ce70c574db2cbef708c9dc641c8d6bd177aca8280228d06def6620204b", "kr100"),
        Ed("jp", "ULJM05836", "1.01", "01.00", "3ac64b0dfd3929b38af028228be5b12eaeb4f8a27107d36083ebc761006463c9"),
        Ed("us100", "ULUS10538", "1.01", "01.00", "de8b32fe297041b9942a5f8bb824316ee5c8ad6dec637d59877e5880b9b0d7e5"),
        Ed("us101", "ULUS10538", "1.00", "01.01", "5bb9028625197539ae119c86734121993d4a34a36ea2158f5077655ceb401950", "us100"),
        Ed("us200", "ULUS10538", "2.00", "02.00", "4b76e0c9abb6090a093e104d823518c40341439f69efd69c241a9f1bd67fe485"),
    )
    val DISC_IDS: Set<String> = ALL.map { it.discId }.toSet()

    /** The update that runs on a disc edition (kr100 -> kr102, us100 -> us101), or null (jp and us200 have none). */
    fun updateOf(base: String): Ed? = ALL.firstOrNull { it.base == base }

    fun get(key: String): Ed? = ALL.firstOrNull { it.key == key }

    fun label(key: String): String = when (key) {
        "kr100" -> Txt.s(R.string.ed_kr100)
        "kr102" -> Txt.s(R.string.ed_kr102)
        "jp" -> Txt.s(R.string.ed_jp)
        "us100" -> Txt.s(R.string.ed_us100)
        "us101" -> Txt.s(R.string.ed_us101)
        "us200" -> Txt.s(R.string.ed_us200)
        else -> key
    }

    /** The edition a PARAM.SFO (disc or PBOOT update) belongs to, or null. */
    fun identify(sfo: Map<String, String>): Ed? =
        ALL.firstOrNull { sfo["DISC_ID"] == it.discId && sfo["DISC_VERSION"] == it.discVersion && sfo["APP_VER"] == it.appVer }

    fun describe(sfo: Map<String, String>): String =
        "${sfo["DISC_ID"] ?: "?"} ${sfo["DISC_VERSION"] ?: "?"} / ${sfo["APP_VER"] ?: "?"}"

    /** kr100 is the data folder itself (the files stay where they are); the others are <root>/editions/<key>. */
    fun dir(root: File, key: String): File = if (key == DEFAULT) root else File(File(root, "editions"), key)

    /** ES_APP_PTR of each edition (game/editions/<key>.h; a test keeps them equal): the dump routes' .poke files hold KR 1.00's. */
    val APP_PTR = mapOf("kr100" to 0xC8B30L, "kr102" to 0xCA330L, "jp" to 0xCA72CL, "us100" to 0xC89F0L, "us101" to 0xCA1B0L, "us200" to 0xC9F2CL)

    /** The game module's library for an edition (kr100 keeps the original name). */
    fun soName(key: String): String = if (key == DEFAULT) "libemotionalsense_game.so" else "libemotionalsense_game_$key.so"

    // The anti-copy check reads a raw sector at each container's start LBA. KR 1.00's are built into the runtime; every other
    // edition gets <edition folder>/disc_lba.txt, from the disc's own ISO9660 directory or these facts about the retail layouts.
    val DISC_LBA_FILES = listOf("INSDIR/DATA.TPA", "INSDIR/STREAMI.TPA", "INSDIR/STREAMS.TPA", "USRDIR/STREAMV.TPA")
    val KNOWN_LBA = mapOf(
        "us100" to listOf(54496L, 151872L, 185712L, 465792L),
        "us200" to listOf(54496L, 431952L, 151872L, 465792L),
    )

    fun writeDiscLba(edata: File, key: String, lbas: Map<String, Long>?) {
        if (key == DEFAULT) return
        val known = KNOWN_LBA[key]?.let { DISC_LBA_FILES.zip(it).toMap() } ?: emptyMap()
        val got = DISC_LBA_FILES.map { it to ((lbas?.get(it)) ?: known[it]) }
        if (got.any { it.second == null }) return
        val text = "# start LBA of the disc's containers (the anti-copy check reads one raw sector there)\n" +  // i18n-ok
            got.joinToString("") { "disc0:/PSP_GAME/${it.first} ${it.second}\n" }
        val f = File(edata, "disc_lba.txt")
        f.parentFile?.mkdirs()
        if (!f.isFile || f.readText() != text) f.writeText(text)
    }
}
