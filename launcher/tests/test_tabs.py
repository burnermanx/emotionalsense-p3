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

    def test_cjk_wrap_keeps_latin_words_whole(self):
        es_i18n.set_language("ja")
        ui = es_gui.Ui(Path(tempfile.mkdtemp()), Path("/nonexistent-es-kit"))
        for ln in ui.wrap("あいうえお Vulkan かきくけこ" * 6, 19, 300):
            self.assertNotIn("Vulk ", ln + " ")


if __name__ == "__main__":
    unittest.main()
