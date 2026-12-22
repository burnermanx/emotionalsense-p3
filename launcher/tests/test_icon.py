import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "launcher"))
try:
    import es_icon
    from PIL import Image
except ImportError:
    es_icon = None


@unittest.skipIf(es_icon is None, "needs Pillow")
class Icon(unittest.TestCase):
    def test_sizes_and_ico(self):
        with tempfile.TemporaryDirectory() as td:
            es_icon.write_all(Path(td))
            with Image.open(Path(td) / "icon.ico") as ico:
                self.assertEqual(ico.info["sizes"], {(n, n) for n in es_icon.SIZES if n <= 256})
        self.assertEqual(es_icon.render(64).getpixel((0, 0))[3], 0)      # rounded corners stay transparent

    def test_window_icon_source(self):
        src = (ROOT / "game" / "app_icon.c").read_text()
        self.assertEqual(len(re.findall(r"0x[0-9a-f]{2}", src)), 64 * 64 * 4)


if __name__ == "__main__":
    unittest.main()
