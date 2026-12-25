"""The one-time reset of high_fps / exact_notes "off" on update."""
import json, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import es_main as m


class HighFpsMigration(unittest.TestCase):
    def test_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp); f = d / "launcher.json"
            f.write_text(json.dumps({"high_fps": "off", "exact_notes": "off"}))
            cfg = m.load_config(d)
            self.assertEqual((cfg["high_fps"], cfg["exact_notes"]), ("auto", "on"))
            saved = json.loads(f.read_text())
            self.assertTrue(saved["high_fps_migrated"])
            f.write_text(json.dumps({**saved, "high_fps": "off"}))     # the player turns it off again
            self.assertEqual(m.load_config(d)["high_fps"], "off")

    def test_fresh_install_keeps_off(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            m.save_config(d, {**m.load_config(d), "high_fps": "off"})
            self.assertEqual(m.load_config(d)["high_fps"], "off")

    def test_on_is_kept(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "launcher.json").write_text(json.dumps({"high_fps": "on"}))
            self.assertEqual(m.load_config(d)["high_fps"], "on")


if __name__ == "__main__":
    unittest.main()
