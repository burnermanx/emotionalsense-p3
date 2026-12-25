"""Keyboard map (round 53): Tk to SDL names, swap, reserved keys, json/env/argv round trip."""
import json
import sys
import os
import tempfile
import unittest
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import es_i18n  # noqa: E402
import es_keymap as km  # noqa: E402
import es_main  # noqa: E402


class Keymap(unittest.TestCase):
    def test_tk_to_sdl(self):
        self.assertEqual(km.from_tk("z", "z"), "z")
        self.assertEqual(km.from_tk("Z", "Z"), "z")
        self.assertEqual(km.from_tk("Return"), "Return")
        self.assertEqual(km.from_tk("KP_Enter"), "Keypad Enter")
        self.assertEqual(km.from_tk("Shift_L"), "Left Shift")
        self.assertEqual(km.from_tk("Prior"), "PageUp")
        self.assertEqual(km.from_tk("KP_5"), "Keypad 5")
        self.assertEqual(km.from_tk("semicolon", ";"), ";")
        self.assertEqual(km.from_tk("eacute", "é"), "é")          # the layout's own character
        self.assertIsNone(km.from_tk("dead_acute", ""))

    def test_default_is_empty_and_roundtrips(self):
        self.assertEqual(km.serialize(km.parse("")), "")
        m = km.parse("cross=x, circle=z ,trigger_left=k")
        self.assertEqual(km.serialize(m), "cross=x,circle=z,trigger_left=k")
        self.assertEqual(km.normalize("trigger_left=k,circle=z,cross=x"), "cross=x,circle=z,trigger_left=k")

    def test_conflict_swaps(self):
        m = dict(km.DEFAULTS)
        self.assertEqual(km.set_key(m, "cross", "x"), km.OK)
        self.assertEqual((m["cross"], m["circle"]), ("x", "z"))
        self.assertEqual(km.set_key(m, "trigger_left", "Left"), km.OK)    # takes the arrow key; the left arrow action gets "none"
        self.assertEqual(m["left"], "none")

    def test_reserved_and_unknown(self):
        m = dict(km.DEFAULTS)
        for k in ("Escape", "escape", "F9", "F11", "F12"):
            self.assertEqual(km.set_key(m, "cross", k), km.RESERVED_KEY)
        self.assertEqual(km.set_key(m, "cross", "none"), km.UNKNOWN)      # only the triggers may be unbound
        self.assertEqual(km.set_key(m, "nope", "k"), km.UNKNOWN)
        self.assertEqual(km.set_key(m, "cross", "a,b"), km.UNKNOWN)
        self.assertEqual(m, km.DEFAULTS)
        self.assertEqual(km.normalize("cross=Escape,bogus=1,circle=k"), "circle=k")

    def test_config_env_and_argv(self):
        es_i18n.set_language("en")
        cfg = dict(es_main.CONFIG_DEFAULTS)
        argv, env = es_main.game_command(Path("/x/game"), Path("/d"), cfg)
        self.assertNotIn("EMOTIONALSENSE_KEYMAP", env)
        self.assertNotIn("--keymap", argv)
        cfg["keymap"] = "cross=x,circle=z"
        argv, env = es_main.game_command(Path("/x/game"), Path("/d"), cfg)
        self.assertEqual(env["EMOTIONALSENSE_KEYMAP"], "cross=x,circle=z")
        self.assertEqual(argv[argv.index("--keymap") + 1], "cross=x,circle=z")

    def test_cli_saves_and_restores(self):
        with mock.patch.dict(os.environ), mock.patch.object(tempfile, "tempdir", None), tempfile.TemporaryDirectory() as td:
            base = ["--data", td, "--kit", td]
            self.assertEqual(es_main.main(base + ["--keymap", "cross=x,start=Escape"]), 0)
            stored = json.loads((Path(td) / "launcher.json").read_text())
            self.assertEqual((stored["keymap"], stored["key_cross"], stored["key_circle"], stored["key_start"]),
                             ("cross=x,circle=z", "X", "Z", "Return"))
            self.assertEqual(es_main.load_config(Path(td))["keymap"], "cross=x,circle=z")
            self.assertEqual(es_main.main(base + ["--keymap", "default"]), 0)
            self.assertEqual(es_main.load_config(Path(td))["keymap"], "")

    def test_file_entries(self):
        # RecompLauncher's names, the old "keymap" text under the new entries, PlayStation button names
        keys, pad = km.from_file({"keymap": "up=i,cross=k", "key_cross": "Shift", "key_r": "Numpad 1",
                                  "pad_cross": "Circle", "pad_l": "L2", "pad_up": "Z"})
        self.assertEqual(keys, "up=i,cross=Left Shift,r=Keypad 1,stick_left=k")
        self.assertEqual(pad, "cross=B,circle=A,l=LT")
        self.assertEqual(km.from_file(km.to_file(keys, pad)), (keys, pad))
        self.assertEqual(km.to_file("", "")["key_trigger_left"], "")

    def test_turntable_is_on_the_shifts(self):
        self.assertEqual((km.DEFAULTS["stick_left"], km.DEFAULTS["stick_right"]), ("Left Shift", "Right Shift"))
        # 0.5.0 wrote its own defaults, E and R, in every file: they are not a choice of the player's
        old = {k: v for k, v in km.to_file("", "").items() if k != "keymap_v"}
        old.update(key_stick_left="E", key_stick_right="R")
        self.assertEqual(km.from_file(old)[0], "")
        self.assertEqual(km.from_file({**old, "key_stick_left": "F"})[0], "stick_left=f")
        # chosen again in this version, they stay
        self.assertEqual(km.from_file({**km.to_file("", ""), "key_stick_left": "E"})[0], "stick_left=e")

    def test_one_changed_entry_swaps(self):
        # RecompLauncher writes only the action the player changed, over a file that has every one
        full = km.to_file("", "")
        got = km.from_file({**full, "pad_cross": "B", "key_cross": "X"})
        self.assertEqual(got, ("cross=x,circle=z", "cross=B,circle=A"))
        swapped = km.to_file(*got)
        self.assertEqual(km.from_file({**swapped, "pad_circle": "B"}), ("cross=x,circle=z", ""))
        # its "Reset to Default" writes every default back
        self.assertEqual(km.from_file({**swapped, "key_cross": "Z", "key_circle": "X", "pad_cross": "A", "pad_circle": "B"}), ("", ""))

    def test_run_writes_the_swap_back(self):
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "launcher.json"
            f.write_text(json.dumps({**km.to_file("", ""), "pad_cross": "B", "unlock": False}))
            km.sync_file(f)
            stored = json.loads(f.read_text())
            self.assertEqual((stored["pad_cross"], stored["pad_circle"], stored["unlock"]), ("B", "A", False))

    def test_mouse_is_refused(self):
        m = dict(km.DEFAULTS)
        for k in ("Mouse Left", "Wheel Up"):
            self.assertEqual(km.set_key(m, "cross", k), km.UNKNOWN)

    def test_save_keeps_the_controller_map(self):
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / "launcher.json").write_text('{"pad_cross": "RB"}')
            es_main.save_config(Path(td), es_main.load_config(Path(td)))
            stored = json.loads((Path(td) / "launcher.json").read_text())
            self.assertEqual((stored["pad_cross"], stored["pad_r"]), ("RB", "A"))
            self.assertEqual(stored["padmap"], "cross=RB,r=A")

    def test_locales_have_the_keys(self):
        for lang in es_i18n.LANGS:
            d = json.loads((Path(es_i18n.__file__).parent / "locales" / (lang + ".json")).read_text(encoding="utf-8"))
            for k in ("options.keyboard", "options.keyboard.reset", "options.keyboard.press", "options.keyboard.none",
                      "options.keyboard.reserved", "options.hint_keyboard", "options.keyboard.default", "options.keyboard.custom",
                      "options.controller", "options.controller.reset", "options.controller.press", "options.hint_controller"):
                self.assertIn(k, d, (lang, k))


class Screen(unittest.TestCase):
    def test_keymap_screen_changes_the_config(self):
        import es_gui
        with tempfile.TemporaryDirectory() as td:
            ui = es_gui.Ui(Path(td), Path(td))
            ui.screen = "keymap"
            ui.km_got("x")                      # nothing selected for capture: the first row (up) takes x, nothing breaks
            self.assertEqual(es_keymap_parse(ui)["up"], "x")
            ui.sel["keymap"] = 4                # cross
            ui.km_got("Escape")                 # reserved: refused, a message
            self.assertEqual(es_keymap_parse(ui)["cross"], "z")
            self.assertTrue(ui.message)
            ui.km_got("k")
            self.assertEqual(es_keymap_parse(ui)["cross"], "k")
            self.assertEqual(es_main.load_config(Path(td))["keymap"], "up=x,cross=k,circle=Up")
            ui.sel["keymap"] = len(es_keymap_rows(ui)) - 1
            ui.key("ok", None)                  # restore
            self.assertEqual(ui.cfg["keymap"], "")
            from PIL import Image
            self.assertIsInstance(ui.compose(), Image.Image)    # the screen draws
            ui.km_pad, ui.sel["keymap"] = True, 4              # the controller list: cross takes the right button
            ui.km_got("B")
            self.assertEqual(ui.cfg["padmap"], "cross=B,circle=A")
            self.assertIsInstance(ui.compose(), Image.Image)
            ui.sel["keymap"] = len(es_keymap_rows(ui)) - 1
            ui.key("ok", None)
            self.assertEqual(ui.cfg["padmap"], "")


def es_keymap_parse(ui):
    return km.parse(ui.cfg["keymap"])


def es_keymap_rows(ui):
    return ui.km_rows()


class NumberPad(unittest.TestCase):
    def test_from_tk(self):
        self.assertEqual(km.from_tk("4", "4", 100, windows=True), "Keypad 4")
        self.assertEqual(km.from_tk("4", "4", 52, windows=True), "4")
        self.assertEqual(km.from_tk("KP_Left", "", 83, windows=False), "Keypad 4")


if __name__ == "__main__":
    unittest.main()
