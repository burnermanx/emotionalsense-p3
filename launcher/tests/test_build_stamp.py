"""Run: python3 -m unittest discover launcher/tests
A header the sources can include (private, game/editions, generated, version.h) rebuilds the objects."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import es_build  # noqa: E402

FAKE_CC = 'for a; do [ "$p" = -o ] && o=$a; p=$a; done; [ -n "$o" ] && : > "$o"; exit 0'


class BuildStamp(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        kit = self.root / "kit"
        (kit / "runtime/game/editions").mkdir(parents=True)
        (kit / "runtime/psprecomp/src").mkdir(parents=True)
        (kit / "runtime/game/editions/kr100.h").write_text("#define A 1\n")
        (kit / "runtime/psprecomp/src/priv.h").write_text("#define B 1\n")
        (kit / "runtime/game/host.c").write_text("int x;\n")
        (kit / "manifest.json").write_text(json.dumps({
            "version": "1", "version_full": "1", "psprecomp_rev": "x", "include_dirs": [], "defines": [], "cflags": [],
            "runtime_sources": ["game/host.c"], "selftest_sources": [], "game_sources": [], "recompiler_sources": [],
            "runtime_warnings": [], "generated_cflags": [], "generated_glob": "djmax_*.c", "link_roles": []}))
        (kit / "target.json").write_text(json.dumps({
            "cc": ["sh", "-c", FAKE_CC, "sh"], "ar": ["sh", "-c", ': > "$2"', "sh"], "include": [], "libs": {},
            "exe": "game", "wrap_format": "%s"}))
        self.kit = es_build.Kit(kit)
        self.gen = self.root / "gen"
        self.gen.mkdir()
        self.out = self.root / "out"

    def tearDown(self):
        self.tmp.cleanup()

    def build(self):
        msgs = []
        es_build.build_game(self.kit, self.gen, self.out, 1, log=msgs.append, mode="selftest")
        return next(m for m in msgs if m.startswith("compiling"))

    def test_any_header_change_recompiles(self):
        rt = self.kit.path("runtime")
        self.assertIn("1 of 1", self.build())
        self.assertIn("0 of 1", self.build())
        for f, new in ((rt / "game/editions/kr100.h", "#define A 2\n"), (rt / "psprecomp/src/priv.h", "#define B 2\n"),
                       (self.gen / "djmax_funcs.h", "void f(void);\n") ):
            f.write_text(new)
            self.assertIn("1 of 1", self.build(), f.name)
            self.assertIn("0 of 1", self.build())
        self.kit.manifest["version_full"] = "1-2-gabc"      # version.h is rewritten from the manifest: the object follows it
        self.assertIn("1 of 1", self.build())


if __name__ == "__main__":
    unittest.main()
