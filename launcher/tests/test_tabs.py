"""Options tabs and the texture-pack invite (round 41e). Run: python3 -m unittest discover launcher/tests"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import es_buttons  # noqa: E402
import es_gui  # noqa: E402
import es_i18n  # noqa: E402


class Host:
    started = 0

    def set_confirm(self, m):
        pass

    def start_texpack(self):
        self.started += 1


class Tabs(unittest.TestCase):
    def ui(self):
        es_i18n.set_language("en")
        return es_gui.Ui(Path(tempfile.mkdtemp()), Path("/nonexistent-es-kit"))

    def test_every_row_in_exactly_one_tab(self):
        ui = self.ui()
        keys = [k for _, ks in es_gui.OPTION_TABS for k in ks]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertEqual(sorted(keys), sorted(r[0] for r in ui.all_option_rows()))

    def test_tab_names_translated_in_every_language(self):
        for lang in es_i18n.LANGS:
            es_i18n.set_language(lang)
            for name, _ in es_gui.OPTION_TABS:
                self.assertNotEqual(es_i18n.t("options.tab." + name), "options.tab." + name, lang)

    def test_keys_switch_tab_and_wrap(self):
        ui, h = self.ui(), Host()
        ui.screen = "options"
        ui.sel["options"] = 3
        ui.key("tab_next", h)
        self.assertEqual((ui.tab, ui.sel["options"]), (1, 0))
        ui.key("tab_prev", h)
        ui.key("tab_prev", h)
        self.assertEqual(ui.tab, len(es_gui.OPTION_TABS) - 1)

    def test_calibrate_row_runs_the_game_only_on_ok(self):
        ui, ran = self.ui(), []
        h = Host()
        h.launch = ran.append
        ui.screen, ui.tab = "options", [n for n, _ in es_gui.OPTION_TABS].index("audio")
        ui.sel["options"] = [r[0] for r in ui.options_rows()].index("calibrate")
        ui.key("left", h)
        ui.key("right", h)
        self.assertEqual(ran, [])
        ui.key("ok", h)
        self.assertEqual(ran, [("--calibrate",)])

    def test_a_calibrated_offset_reaches_the_game(self):
        import es_main
        data = Path(tempfile.mkdtemp())
        (data / "launcher.json").write_text('{"audio_offset": 372, "video_offset": -44}')   # what game/calib.c writes
        argv, _ = es_main.game_command(Path("/x/game"), data, es_main.load_config(data), ("--calibrate",))
        self.assertEqual(argv[argv.index("--audio-offset") + 1], "372")
        self.assertEqual(argv[argv.index("--video-offset") + 1], "-44")
        self.assertEqual(argv[-1], "--calibrate")

    def test_offset_arrows_reach_zero_from_a_calibrated_value(self):
        ui = self.ui()
        for start, d, want in ((57, -1, 55), (57, 1, 60), (-37, 1, -35), (-37, -1, -40), (5, -1, 0), (-5, 1, 0), (500, 1, 500)):
            ui.cfg["audio_offset"] = start
            ui.change("audio_offset", d, Host())
            self.assertEqual(ui.cfg["audio_offset"], want, (start, d))

    def test_tab_pills_follow_the_style(self):
        self.assertEqual(es_buttons.tab_pills("xbox"), (("LB", "LT"), ("RB", "RT")))
        self.assertEqual(es_buttons.tab_pills("playstation"), (("L1", "L2"), ("R1", "R2")))
        self.assertEqual(es_buttons.tab_pills("switch"), (("L", "ZL"), ("R", "ZR")))

    def test_invite_later_opens_textures_tab_now_starts_build(self):
        ui, h = self.ui(), Host()
        ui.screen = "invite"
        ui.key("down", h)
        ui.key("ok", h)
        self.assertEqual((ui.screen, ui.tab), ("options", 1))
        ui.screen = "invite"
        ui.sel["invite"] = 0
        ui.key("ok", h)
        self.assertEqual((ui.screen, ui.tp_state, h.started), ("texpack", "working", 1))

    def test_calibration_offer_after_a_preparation_only_once(self):
        import es_main
        ran = []
        for pick, launched in ((0, [("--calibrate",)]), (1, [])):
            ui, h = self.ui(), Host()
            h.launch = ran.append
            ui.calib_next = "play"                          # a preparation ended well
            ui.after_offers("play")
            self.assertEqual(ui.screen, "calib_prompt")
            ran.clear()
            ui.sel["calib_prompt"] = pick
            ui.key("ok", h)
            self.assertEqual((ui.screen, ran), ("play", launched))
            self.assertTrue(es_main.load_config(ui.data)["calib_prompted"])
            ui.calib_next = "play"                          # another preparation
            ui.after_offers("play")
            self.assertEqual(ui.screen, "play")

    def test_calibration_offer_waits_for_the_texture_pack_and_needs_a_preparation(self):
        for state in ("done", "failed"):
            ui, h = self.ui(), Host()
            ui.calib_next, ui.screen = "play", "invite"
            ui.sel["invite"] = 0
            ui.key("ok", h)                                 # build the pack now
            self.assertEqual(ui.screen, "texpack")
            ui.tp_state = state
            ui.key("ok", h)
            self.assertEqual((ui.screen, ui.calib_next), ("calib_prompt", "options"))
        ui, h = self.ui(), Host()                           # no preparation (a failed one sets nothing): no offer
        ui.screen, ui.sel["invite"] = "invite", 1
        ui.key("ok", h)
        self.assertEqual(ui.screen, "options")

    def test_cjk_wrap_keeps_latin_words_whole(self):
        es_i18n.set_language("ja")
        ui = es_gui.Ui(Path(tempfile.mkdtemp()), Path("/nonexistent-es-kit"))
        for ln in ui.wrap("あいうえお Vulkan かきくけこ" * 6, 19, 300):
            self.assertNotIn("Vulk ", ln + " ")


if __name__ == "__main__":
    unittest.main()
