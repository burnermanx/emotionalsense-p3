"""Run: python3 -m unittest discover launcher/tests
A Linux kit (target.json "game_lib", round 66) links the game as a shared library and builds the shell as the executable; a kit without
the key (Windows) links the executable as before."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import es_build  # noqa: E402

# a compiler that records its command line and creates its -o file
FAKE_CC = 'echo "$@" >> "$LOG"; for a; do [ "$p" = -o ] && o=$a; p=$a; done; [ -n "$o" ] && : > "$o"; exit 0'


class ShellLink(unittest.TestCase):
    def kit(self, root: Path, extra: dict) -> es_build.Kit:
        k = root / "kit"
        (k / "runtime/game/editions").mkdir(parents=True)
        (k / "runtime/shell").mkdir()
        (k / "runtime/game/host.c").write_text("int x;\n")
        (k / "runtime/shell/main.c").write_text("int main(void){return 0;}\n")
        (k / "manifest.json").write_text(json.dumps({
            "version": "1", "version_full": "1", "psprecomp_rev": "x", "include_dirs": [], "defines": [], "cflags": [],
            "runtime_sources": [], "selftest_sources": [], "game_sources": ["game/host.c"], "recompiler_sources": [],
            "runtime_warnings": [], "generated_cflags": [], "generated_glob": "djmax_*.c", "link_roles": [],
            "shell_source": "shell/main.c", "editions": {"kr100": {"wrap": ["psp_func_08000000"]}}}))
        (k / "target.json").write_text(json.dumps(dict({
            "cc": ["sh", "-c", FAKE_CC, "sh"], "ar": ["sh", "-c", ': > "$2"', "sh"], "include": [],
            "libs": {"sdl2": ["libSDL2.so"], "dl": ["-ldl"]}, "exe": "game", "wrap_format": "-Wl,--wrap=%s"}, **extra)))
        return es_build.Kit(k)

    def run_build(self, extra):
        import os
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            os.environ["LOG"] = str(root / "cc.log")
            gen = root / "gen"
            gen.mkdir()
            (gen / "djmax_funcs_000.c").write_text("int y;\n")
            exe = es_build.build_game(self.kit(root, extra), gen, root / "out", 1, log=lambda m: None)
            return exe.name, sorted(p.name for p in (root / "out").iterdir() if p.is_file()), (root / "cc.log").read_text().splitlines()

    def test_linux_kit_builds_a_library_and_the_shell(self):
        exe, files, log = self.run_build({"game_lib": "libgame.so", "cflags": ["-fPIC"]})
        self.assertEqual(exe, "game")
        self.assertIn("libgame.so", files)
        link = next(l for l in log if "-shared" in l)
        self.assertIn("-Wl,--wrap=psp_func_08000000", link)
        self.assertIn("libgame.so", link)
        shell = next(l for l in log if "main.c" in l and "-ldl" in l)
        self.assertIn("-o", shell)
        self.assertIn("-fPIC", shell)

    def test_other_kits_link_the_executable(self):
        exe, files, log = self.run_build({})
        self.assertEqual(exe, "game")
        self.assertNotIn("libgame.so", files)
        self.assertFalse(any("-shared" in l for l in log))


if __name__ == "__main__":
    unittest.main()
