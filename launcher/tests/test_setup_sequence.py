"""Round 54: the setup screen takes every edition's disc, then the optional update of that edition, then prepares
the base and the update in order. Synthetic SFOs only (the image reader is replaced); no real disc is read."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import es_edition  # noqa: E402
import es_gui  # noqa: E402
import es_i18n  # noqa: E402
import es_pipeline  # noqa: E402
import es_prepare  # noqa: E402
from es_pipeline import PipelineError  # noqa: E402

SFO = {k: {"DISC_ID": e.disc_id, "DISC_VERSION": e.disc_version, "APP_VER": e.app_ver, "TITLE": "T"} for k, e in es_edition.EDITIONS.items()}


class FakeIso:
    sfo = {}

    def __init__(self, p): pass
    def walk(self): return [mock.Mock(path="PSP_GAME/PARAM.SFO"), mock.Mock(path="PSP_GAME/SYSDIR/EBOOT.BIN")]
    def read_file(self, e): return b""
    def close(self): pass


class SetupSequence(unittest.TestCase):
    def setUp(self):
        es_i18n.set_language("en")
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.ui = es_gui.Ui(Path(td.name), Path(td.name) / "kit")

    def choose(self, sfo):
        with mock.patch.object(es_pipeline, "Iso9660", FakeIso), mock.patch.object(es_pipeline, "parse_sfo", lambda b: sfo):
            self.ui.set_iso(Path("x.iso"))

    def test_every_edition_disc_is_accepted_with_its_edition(self):
        for k in ("kr100", "jp", "us100", "us200"):
            self.choose(SFO[k])
            self.assertEqual((self.ui.iso_status[0], self.ui.iso_edition), ("ok", k))

    def test_other_disc_id_is_refused(self):
        self.choose({"DISC_ID": "ULES00000", "TITLE": "X", "DISC_VERSION": "1.00", "APP_VER": "01.00"})
        self.assertEqual(self.ui.iso_status[0], "err")
        self.assertNotIn("Korean", self.ui.iso_status[1])

    def test_update_row_follows_the_disc(self):
        self.assertFalse(self.ui.setup_update_ok())
        for k, want in (("kr100", True), ("us100", True), ("jp", False), ("us200", False)):
            self.choose(SFO[k])
            self.assertEqual(self.ui.setup_update_ok(), want, k)

    def test_update_of_another_edition_is_refused_and_the_right_one_kept(self):
        self.choose(SFO["kr100"])
        for upd, ok in (("us101", False), ("kr102", True)):
            with mock.patch.object(es_prepare, "find_pboot", lambda p: p), mock.patch.object(es_prepare, "update_edition", lambda p, u=upd: es_edition.EDITIONS[u]):
                self.assertEqual(self.ui.set_setup_update(Path("PBOOT.PBP")), ok)
        self.assertEqual(self.ui.upd_edition, "kr102")
        self.assertIn("1.02", self.ui.upd_text)

    def test_a_new_image_drops_the_chosen_update(self):
        self.ui.upd_edition, self.ui.upd_src = "kr102", Path("p")
        self.choose(SFO["jp"])
        self.assertIsNone(self.ui.upd_edition)

    def test_continue_prepares_base_then_update(self):
        self.choose(SFO["us100"])
        self.assertEqual(self.ui.prepare_stages(Path("x.iso")), [("us100", Path("x.iso"), None)])
        self.ui.upd_edition, self.ui.upd_src = "us101", Path("PBOOT.PBP")
        self.assertEqual(self.ui.prepare_stages(Path("x.iso")),
                         [("us100", Path("x.iso"), None), ("us101", None, Path("PBOOT.PBP"))])
        self.assertEqual(self.ui.prepare_stages(None), [("us101", None, Path("PBOOT.PBP"))])


class OtherDisc(unittest.TestCase):
    """Round 55: the play screen always offers "Prepare another disc..."; its setup screen has a back."""
    def setUp(self):
        es_i18n.set_language("en")
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.ui = es_gui.Ui(Path(td.name), Path(td.name) / "kit")
        self.ready = ["jp"]
        p = mock.patch.object(self.ui.es_main, "prepared_editions", lambda *a: list(self.ready))
        p.start()
        self.addCleanup(p.stop)
        self.ui.edition, self.ui.screen = "jp", "play"
        self.host = mock.Mock()

    def ids(self):
        return [i for i, _ in self.ui.play_items()]

    def mids(self):
        return [i for i, _ in self.ui.manage_items()]

    def test_row_is_there_with_one_edition_and_the_edition_row_is_not(self):
        self.assertIn("other_disc", self.mids())
        self.assertNotIn("edition", self.ids())
        self.assertEqual(self.ids(), ["play", "options", "manage", "quit"])

    def test_no_row_when_nothing_is_prepared(self):
        self.ready = []
        self.assertNotIn("other_disc", self.mids())

    def test_ok_opens_setup_with_back_and_back_changes_nothing(self):
        self.ui.sel["play"] = self.ids().index("manage")
        self.ui.key("ok", self.host)
        self.assertEqual(self.ui.screen, "manage")
        self.ui.key("ok", self.host)            # the first row of "Disc and save"
        self.assertEqual((self.ui.screen, self.ui.setup_back), ("setup", True))
        self.ui.key("back", self.host)
        self.assertEqual((self.ui.screen, self.ui.edition, self.ui.setup_back), ("play", "jp", False))

    def test_every_screen_ends_above_the_footer(self):
        H = es_gui.H
        for ed in (["jp"], ["jp", "us100"]):
            for au in (None, {"version": "9.9", "url": "x", "notes": "n"}):
                for msg in ("", "x " * 150):
                    self.ready = ed
                    self.ui.message = msg
                    with mock.patch.object(self.ui, "app_update_offer", lambda: au), \
                         mock.patch.object(self.ui.es_main, "preparable_updates", lambda *a: ["kr102"]):
                        for scr, rows in (("play", self.ui.play_items()), ("manage", self.ui.manage_items())):
                            nl = 1 + (len(self.ui.wrap(msg, 19, 800)[:4]) if msg else 0)
                            y0 = 262 + max(0, nl - 1) * 28
                            step = 42 if len(rows) < 6 else 36
                            for sel in range(len(rows)):
                                first, vis = self.ui.item_window(len(rows), sel, y0, step)
                                self.assertLessEqual(first, sel)
                                self.assertLess(sel, first + vis)
                                self.assertLessEqual(y0 + (vis - 1) * step + 34, H - 60, (scr, ed, bool(au), bool(msg)))
                            self.ui.screen = scr
                            self.ui.compose()      # draws without error

    def test_manage_back_returns_and_save_message_stays_there(self):
        self.ui.screen = "manage"
        self.ui.sel["manage"] = self.mids().index("save")
        self.ui.key("ok", self.host)
        self.assertEqual(self.ui.screen, "manage")
        self.assertTrue(self.ui.message)
        self.ui.key("back", self.host)
        self.assertEqual(self.ui.screen, "play")

    def test_update_row_asks_for_a_file_path(self):
        self.ui.screen = "manage"
        self.ui.sel["manage"] = 0
        with mock.patch.object(self.ui.es_main, "preparable_updates", lambda *a: ["kr102"]), \
             mock.patch.object(self.ui, "set_update", return_value=True) as su:
            self.ui.sel["manage"] = self.mids().index("update")
            self.host.ask_dir.return_value = "/x/PSP/GAME/ULKS46236/PBOOT.PBP"
            self.ui.key("ok", self.host)
        su.assert_called_once_with(Path("/x/PSP/GAME/ULKS46236/PBOOT.PBP"))

    def test_first_run_setup_has_no_back(self):
        self.ui.screen = "setup"
        self.ui.key("back", self.host)
        self.assertEqual(self.ui.screen, "setup")

    def test_after_the_second_edition_the_edition_row_shows(self):
        self.ready = ["jp", "us100"]
        self.assertIn("edition", self.ids())


if __name__ == "__main__":
    unittest.main()
