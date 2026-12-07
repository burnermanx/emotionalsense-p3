"""game/opt_json.c: the host's read-change-write of launcher.json keeps the other keys, never overwrites a damaged file."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

GAME = Path(__file__).resolve().parents[2] / "game"
MAIN = r'''
#include "opt_json.h"
#include <stdio.h>
int main(int c, char **v) { if (c == 5) return es_json_set(v[1], v[2], v[3]) ? 3 : 0;
    char b[64]; es_json_get(v[1], v[2], b, sizeof b); puts(b); return 0; }
'''


@unittest.skipUnless(shutil.which("cc"), "no C compiler")
class OptJson(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        (cls.tmp / "m.c").write_text(MAIN)
        cls.exe = cls.tmp / "m"
        subprocess.run(["cc", "-I", str(GAME), "-o", str(cls.exe), str(cls.tmp / "m.c"), str(GAME / "opt_json.c")], check=True)

    def run_set(self, d, key, val):
        return subprocess.run([str(self.exe), str(d), key, val, "x"]).returncode

    def test_keeps_other_keys_and_matches_python_layout(self):
        d = Path(tempfile.mkdtemp())
        cfg = {"language": "pt-BR", "unlock": True, "button_style": "auto", "n": 3, "texture_pack": ""}
        (d / "launcher.json").write_text(json.dumps(cfg, indent=1))
        self.assertEqual(self.run_set(d, "button_style", "xbox"), 0)
        cfg["button_style"] = "xbox"
        self.assertEqual((d / "launcher.json").read_text(), json.dumps(cfg, indent=1))
        self.assertEqual(self.run_set(d, "aa", "ssaa2"), 0)       # a new key is appended
        cfg["aa"] = "ssaa2"
        self.assertEqual(json.loads((d / "launcher.json").read_text()), cfg)
        self.assertFalse((d / "launcher.json.tmp").exists())
        out = subprocess.run([str(self.exe), str(d), "aa"], capture_output=True, text=True).stdout.strip()
        self.assertEqual(out, "ssaa2")

    def test_damaged_file_is_left_alone(self):
        d = Path(tempfile.mkdtemp())
        for bad in ('{"a": ', '{"a": {"b": 1', "[1]", '{"a": 1} x'):
            (d / "launcher.json").write_text(bad)
            self.assertEqual(self.run_set(d, "k", "v"), 3)
            self.assertEqual((d / "launcher.json").read_text(), bad)

    def test_nested_value_is_kept_and_special_characters_are_escaped(self):
        # round 53: the launcher's app_update_info is an object; a quote or backslash is a valid key name of the keyboard map
        d = Path(tempfile.mkdtemp())
        cfg = {"a": 1, "app_update_info": {"version": "0.4.0", "notes": "a } \" { b", "list": [1, {"x": "]"}]}, "b": "c"}
        (d / "launcher.json").write_text(json.dumps(cfg, indent=1))
        spec = 'cross=\\,circle=\"'
        self.assertEqual(subprocess.run([str(self.exe), str(d), "keymap", spec, "x"]).returncode, 0)
        cfg["keymap"] = spec
        self.assertEqual(json.loads((d / "launcher.json").read_text()), cfg)

    def test_missing_file_is_created(self):
        d = Path(tempfile.mkdtemp())
        self.assertEqual(self.run_set(d, "k", "v"), 0)
        self.assertEqual(json.loads((d / "launcher.json").read_text()), {"k": "v"})


if __name__ == "__main__":
    unittest.main()
