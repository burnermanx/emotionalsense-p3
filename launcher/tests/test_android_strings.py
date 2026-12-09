"""Android app texts (round 63): every values-<lang>/strings.xml has the keys of values/strings.xml, and no visible
text is left as a literal in the .kt files (mark a deliberate one with a trailing `// i18n-ok`)."""
import re
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

MAIN = Path(__file__).resolve().parents[2] / "android" / "app" / "src" / "main"
RES = MAIN / "res"
KT = MAIN / "java" / "io" / "emotionalsense" / "p3"
LANGS = ["pt", "es", "ja", "ko"]

# a literal passed to a place the player reads
LIT = r'"[^"]*[A-Za-zÀ-ɏ぀-ヿ一-鿿가-힯][^"]*"'
PATTERNS = [
    r'\btext\s*=\s*' + LIT,
    r'add(?:SpinnerRow|CheckBoxRow|SectionCard|HintRow)\([^,]+,\s*"',
    r'styleActionButton\([^,]+,\s*"',
    r'\.set(?:Title|Message|PositiveButton|NegativeButton|NeutralButton|ContentTitle|ContentText)\(\s*"',
    r'Toast\.makeText\([^)]*"',
    r'(?:appendLog|PrepareJob\.log)\(\s*"',
    r'(?:_LABELS|_NAMES)\s*(?:=|get\(\)\s*=)\s*listOf\(\s*"',
]


def keys(path):
    root = ET.parse(path).getroot()
    return {e.get("name") for e in root if e.tag in ("string", "plurals") and e.get("translatable") != "false"}


class AndroidStrings(unittest.TestCase):
    def test_same_keys(self):
        base = keys(RES / "values" / "strings.xml")
        self.assertGreater(len(base), 100)
        for lg in LANGS:
            got = keys(RES / f"values-{lg}" / "strings.xml")
            self.assertEqual(base - got, set(), f"{lg} lacks keys")
            self.assertEqual(got - base, set(), f"{lg} has extra keys")

    def test_no_literal_texts(self):
        bad = []
        for f in sorted(KT.glob("*.kt")):
            for n, line in enumerate(f.read_text(encoding="utf8").splitlines(), 1):
                s = line.strip()
                if s.startswith(("//", "*", "/*")) or "i18n-ok" in line:
                    continue
                if any(re.search(p, line) for p in PATTERNS):
                    bad.append(f"{f.name}:{n}: {s[:100]}")
        self.assertEqual(bad, [], "literal texts (use strings.xml or mark // i18n-ok)")


if __name__ == "__main__":
    unittest.main()
