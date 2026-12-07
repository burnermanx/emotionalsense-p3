"""The Android app has no JVM test setup: this checks that Edition.kt (the port of es_edition.py) and the kit script agree
with the Python tables, so a new edition cannot be added on one side only. Run: python3 -m unittest discover launcher/tests"""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import es_edition  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
KT = (ROOT / "android/app/src/main/java/io/emotionalsense/p3/Edition.kt").read_text()


class AndroidEdition(unittest.TestCase):
    def test_table_matches_python(self):
        rows = re.findall(r'Ed\("(\w+)", "(\w+)", "([\d.]+)", "([\d.]+)", "([0-9a-f]{64})"(?:, "(\w+)")?\)', KT)
        got = {r[0]: (r[1], r[2], r[3], r[4], r[5] or None) for r in rows}
        want = {e.key: (e.disc_id, e.disc_version, e.app_ver, e.sha256, e.base)
                for e in es_edition.EDITIONS.values() if e.supported}
        self.assertEqual(got, want)

    def test_lba_facts_match_python(self):
        for key, nums in es_edition.KNOWN_LBA.items():
            m = re.search(rf'"{key}" to listOf\(([^)]*)\)', KT)
            self.assertIsNotNone(m, key)
            self.assertEqual([int(x) for x in re.findall(r"(\d+)L", m.group(1))], list(nums))
        self.assertEqual(re.findall(r'"((?:INS|USR)DIR/\w+\.TPA)"', KT.split("DISC_LBA_FILES")[1].split("\n")[0]),
                         list(es_edition.DISC_LBA_FILES))

    def test_kit_script_builds_every_supported_edition(self):
        sh = (ROOT / "scripts/android_build_deps.sh").read_text()
        m = re.search(r'ALL_EDITIONS="([^"]+)"', sh)
        self.assertIsNotNone(m)
        self.assertEqual(sorted(m.group(1).split()), sorted(es_edition.EDITIONS))

    def test_app_ptr_matches_python(self):
        import es_texpack
        m = re.search(r"val APP_PTR = mapOf\(([^)]*)\)", KT)
        got = {k: int(v, 16) for k, v in re.findall(r'"(\w+)" to 0x([0-9A-F]+)L', m.group(1))}
        self.assertEqual(got, es_texpack.APP_PTR)


if __name__ == "__main__":
    unittest.main()
