"""The updates are editions of their own (round 51): PBOOT.PBP + DATA.TPA, prepared on the base edition's disc.
Run: python3 -m unittest discover launcher/tests"""
import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import es_edition  # noqa: E402
import es_i18n  # noqa: E402
import es_main  # noqa: E402
import es_prepare  # noqa: E402
from es_pipeline import PipelineError  # noqa: E402


def make_tpa(path: Path, hashes, payload=b"x" * 16):
    path.parent.mkdir(parents=True, exist_ok=True)
    n = len(hashes)
    off = 12 + 16 * n
    table = b"".join(struct.pack("<IIII", h, len(payload), off + i * len(payload), 0) for i, h in enumerate(hashes))
    body = payload * n
    path.write_bytes(struct.pack("<III", 0x0004C0DA, n << 16, len(table) + len(body)) + table + body)


def make_sfo(disc_id, ver, app):
    keys = [("APP_VER", app), ("DISC_ID", disc_id), ("DISC_VERSION", ver)]
    kt = b"".join(k.encode() + b"\0" for k, _ in keys)
    dt = b"".join(v.encode().ljust(16, b"\0") for _, v in keys)
    ents, ko = b"", 0
    for i, (k, v) in enumerate(keys):
        ents += struct.pack("<HHIII", ko, 0x0204, len(v) + 1, 16, i * 16)
        ko += len(k) + 1
    ktab = 20 + 16 * len(keys)
    return b"\0PSF" + struct.pack("<IIII", 0x101, ktab, ktab + len(kt), len(keys)) + ents + kt + dt


def make_pbp(path: Path, sfo: bytes, psp=b"PSPDATA"):
    parts = [sfo, b"", b"", b"", b"", b"", psp, b"P" * 16]
    off, offs = 40, []
    for p in parts:
        offs.append(off)
        off += len(p)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\0PBP" + struct.pack("<I8I", 0x10000, *offs) + b"".join(parts))


def make_base(root: Path, edition="kr100", disc_id="ULKS46236"):
    d = es_edition.edition_dir(root, edition)
    make_tpa(d / "disc/PSP_GAME/INSDIR/DATA.TPA", [1, 2, 3])
    (d / ".extracted.json").write_text("{}")
    return d


class Update(unittest.TestCase):
    def setUp(self):
        es_i18n.set_language("en")

    def test_find_pboot_in_a_folder_or_as_a_file_and_refuse_the_exe(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            make_pbp(td / "upd/PSP/GAME/ULKS46236/PBOOT.PBP", make_sfo("ULKS46236", "1.01", "01.02"))
            f = td / "upd/PSP/GAME/ULKS46236/PBOOT.PBP"
            self.assertEqual(es_prepare.find_pboot(td / "upd"), f)
            self.assertEqual(es_prepare.find_pboot(f), f)
            exe = td / "patch.exe"
            exe.write_bytes(b"MZ")
            for bad in (exe, td / "nothing", td / "upd/PSP/GAME/ULKS46236/DATA.TPA"):
                with self.assertRaises(PipelineError):
                    es_prepare.find_pboot(bad)

    def test_the_sfo_of_the_pboot_names_the_update_edition(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            make_pbp(td / "k/PBOOT.PBP", make_sfo("ULKS46236", "1.01", "01.02"))
            make_pbp(td / "u/PBOOT.PBP", make_sfo("ULUS10538", "1.00", "01.01"))
            make_pbp(td / "d/PBOOT.PBP", make_sfo("ULUS10538", "2.00", "02.00"))      # a PSN SFO is not an update
            self.assertEqual(es_prepare.update_edition(td / "k/PBOOT.PBP").key, "kr102")
            self.assertEqual(es_prepare.update_edition(td / "u/PBOOT.PBP").key, "us101")
            with self.assertRaises(PipelineError):
                es_prepare.update_edition(td / "d/PBOOT.PBP")
            (td / "x.PBP").write_bytes(b"nope")
            with self.assertRaises(PipelineError):
                es_prepare.read_pbp(td / "x.PBP")

    def test_the_update_needs_its_base_and_extracts_to_a_memory_stick_layout(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            root = td / "data"
            src = td / "upd/PSP/GAME/ULKS46236"
            make_pbp(src / "PBOOT.PBP", make_sfo("ULKS46236", "1.01", "01.02"))
            make_tpa(src / "DATA.TPA", [2, 3, 4])
            edata = es_edition.edition_dir(root, "kr102")
            kit = td / "kit"
            o = es_prepare.PrepareOptions(iso=None, data_dir=edata, kit_dir=kit, edition="kr102", update_src=td / "upd", root=root)
            p = es_prepare.Preparer(o, log=lambda s: None)
            with self.assertRaises(PipelineError) as c:       # no base yet
                p.verify()
            self.assertIn("kr100", str(c.exception))
            make_base(root)
            info = p.verify()
            self.assertEqual(info["disc_id"], "ULKS46236")
            p.extract(info)
            inst = edata / "ms/PSP/GAME/ULKS46236"
            self.assertTrue((inst / "PBOOT.PBP").is_file() and (inst / "DATA.TPA").is_file())
            # a PBOOT that is the other edition's is refused
            o2 = es_prepare.PrepareOptions(iso=None, data_dir=es_edition.edition_dir(root, "us101"), kit_dir=kit, edition="us101",
                                           update_src=td / "upd", root=root)
            with self.assertRaises(PipelineError):
                es_prepare.Preparer(o2, log=lambda s: None).verify()

    def test_a_data_tpa_of_another_game_or_a_broken_one_is_refused(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            root = td / "data"
            make_base(root)
            src = td / "upd"
            make_pbp(src / "PBOOT.PBP", make_sfo("ULKS46236", "1.01", "01.02"))
            o = es_prepare.PrepareOptions(iso=None, data_dir=es_edition.edition_dir(root, "kr102"), kit_dir=td, edition="kr102",
                                          update_src=src, root=root)
            p = es_prepare.Preparer(o, log=lambda s: None)
            make_tpa(src / "DATA.TPA", [9])                    # no hash in common with the disc's
            with self.assertRaises(PipelineError):
                p.extract(p.verify())
            (src / "DATA.TPA").write_bytes(b"\0" * 64)
            with self.assertRaises(PipelineError):
                p.extract(p.verify())

    def test_the_base_save_is_copied_once_with_a_backup_and_never_over_a_save(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            base = make_base(root)
            sd = es_prepare.save_dir_of(base, "ULKS46236")
            sd.mkdir(parents=True)
            (sd / "SD.BIN").write_bytes(b"save")
            (base / "es_scores.json").write_text("{}")
            e = es_edition.EDITIONS["kr102"]
            new = es_prepare.copy_base_save(root, e)
            self.assertEqual(new.read_bytes(), b"save")
            self.assertEqual(len(list((base / "save-backups").glob("SD-*.BIN"))), 1)
            self.assertTrue((es_edition.edition_dir(root, "kr102") / "es_scores.json").exists())
            new.write_bytes(b"played")
            self.assertIsNone(es_prepare.copy_base_save(root, e))     # it already has a save
            self.assertEqual(new.read_bytes(), b"played")

    def test_the_old_save_folder_is_imported_once_and_never_over_a_new_one(self):
        with tempfile.TemporaryDirectory() as td:
            old_name = "%3C%3E" if sys.platform.startswith("win") else "<>"
            sd = Path(td) / "ms/PSP/SAVEDATA"
            (sd / ("ULKS46236" + old_name)).mkdir(parents=True)
            (sd / ("ULKS46236" + old_name) / "SD.BIN").write_bytes(b"old")
            self.assertEqual(es_prepare.save_file(Path(td)).read_bytes(), b"old")
            self.assertEqual(es_prepare.save_file(Path(td)), sd / "ULKS46236" / "SD.BIN")
            self.assertFalse((sd / ("ULKS46236" + old_name)).exists())
            (sd / ("ULKS46236" + old_name)).mkdir()                  # both exist now: nothing changes
            (sd / ("ULKS46236" + old_name) / "SD.BIN").write_bytes(b"older")
            self.assertEqual(es_prepare.save_file(Path(td)).read_bytes(), b"old")
            self.assertEqual((sd / ("ULKS46236" + old_name) / "SD.BIN").read_bytes(), b"older")

    def test_the_base_save_is_found_in_the_old_folder(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            base = make_base(root)
            old = base / "ms/PSP/SAVEDATA" / ("ULKS46236" + ("%3C%3E" if sys.platform.startswith("win") else "<>"))
            old.mkdir(parents=True)
            (old / "SD.BIN").write_bytes(b"save")
            new = es_prepare.copy_base_save(root, es_edition.EDITIONS["kr102"])
            self.assertEqual(new.read_bytes(), b"save")
            self.assertEqual(new.parent.name, "ULKS46236")

    def test_removing_an_update_edition_keeps_its_saves(self):
        with tempfile.TemporaryDirectory() as td:
            ed = Path(td) / "editions/kr102"
            for n in ("game/x", "gen/y.c", "module/eboot.elf", "ms/PSP/GAME/ULKS46236/PBOOT.PBP", "ms/PSP/SAVEDATA/ULKS46236<>/SD.BIN"):
                (ed / n).parent.mkdir(parents=True, exist_ok=True)
                (ed / n).write_bytes(b"1")
            (ed / "prepared.json").write_text("{}")
            es_prepare.remove_update_edition(ed)
            self.assertFalse((ed / "game").exists() or (ed / "ms/PSP/GAME").exists() or (ed / "prepared.json").exists())
            self.assertTrue((ed / "ms/PSP/SAVEDATA/ULKS46236<>/SD.BIN").exists())


class LastEditionAndNotice(unittest.TestCase):
    def setUp(self):
        es_i18n.set_language("en")

    def test_unknown_or_unprepared_last_edition_falls_back_to_kr100(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            for key in ("auto", "kr102", "nope", "us200"):
                self.assertEqual(es_main.last_edition(td, {"edition": key}, td / "kit"), "kr100")

    def test_edition_is_remembered_without_losing_other_options(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            (td / "launcher.json").write_text(json.dumps({"scale": "3"}))
            cfg = es_main.load_config(td)
            es_main.remember_edition(td, cfg, "us101")
            back = json.loads((td / "launcher.json").read_text())
            self.assertEqual((back["edition"], back["scale"]), ("us101", "3"))

    def test_the_old_update_folder_gives_one_notice_and_stays(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            self.assertIsNone(es_main.update_notice(td, es_main.load_config(td)))
            make_tpa(td / "update/DATA.TPA", [1])
            cfg = es_main.load_config(td)
            self.assertIn("kr102", es_main.update_notice(td, cfg))
            self.assertIsNone(es_main.update_notice(td, es_main.load_config(td)))      # only once
            self.assertTrue((td / "update/DATA.TPA").exists())


class PickerLogic(unittest.TestCase):
    """The edition picker of the launcher window (round 51b): the list, the last used, the update row, the old-folder migration."""

    def setUp(self):
        es_i18n.set_language("en")
        self.td = tempfile.TemporaryDirectory()
        self.addCleanup(self.td.cleanup)
        self.root = Path(self.td.name)

    def prepared(self, *keys):
        return mock.patch.object(es_prepare.Preparer, "is_prepared", lambda me: me.o.edition in keys)

    def ui(self):
        import es_gui
        return es_gui.Ui(self.root, self.root / "kit")

    def test_prepared_editions_keep_the_table_order_and_updates_need_their_base(self):
        with self.prepared("us200", "kr100", "kr102"):
            self.assertEqual(es_main.prepared_editions(self.root, self.root / "kit"), ["kr100", "kr102", "us200"])
            self.assertEqual(es_main.preparable_updates(self.root, self.root / "kit"), ["kr102"])
        with self.prepared("kr100", "us100"):
            self.assertEqual(es_main.preparable_updates(self.root, self.root / "kit"), ["kr102", "us101"])
        with self.prepared():
            self.assertEqual(es_main.preparable_updates(self.root, self.root / "kit"), [])

    def test_the_window_opens_on_the_last_edition_and_the_picker_cycles_prepared_ones(self):
        (self.root / "launcher.json").write_text(json.dumps({"edition": "us200", "language": "en"}))
        with self.prepared("kr100", "us200", "jp"):
            ui = self.ui()
            self.assertEqual(ui.edition, "us200")
            self.assertEqual([r for r, _ in ui.play_items()][:2], ["play", "edition"])
            ui.cycle_edition(1)
            self.assertEqual(ui.edition, "kr100")      # wraps; the table order is kr100, jp, us200
            ui.cycle_edition(-1)
            self.assertEqual(ui.edition, "us200")
            self.assertEqual(ui.edition_name("us200"), "USA PSN 2.00")
        with self.prepared("kr100"):                   # one edition only: no picker row, and no update row without a base
            self.assertNotIn("edition", [r for r, _ in self.ui().play_items()])

    def test_set_update_needs_the_base_and_remembers_the_edition(self):
        make_pbp(self.root / "u/PSP/GAME/ULKS46236/PBOOT.PBP", make_sfo("ULKS46236", "1.01", "01.02"))
        with self.prepared("us100"):
            ui = self.ui()
            self.assertFalse(ui.set_update(self.root / "u"))
            self.assertIn("kr100", ui.message)
        with self.prepared("kr100"):
            ui = self.ui()
            self.assertTrue(ui.set_update(self.root / "u"))
            self.assertEqual(ui.upd_edition, "kr102")

    def test_finishing_an_update_selects_it_and_copies_the_base_save_once(self):
        sd = es_prepare.save_dir_of(self.root, "ULKS46236")
        sd.mkdir(parents=True)
        (sd / "SD.BIN").write_bytes(b"save")
        with self.prepared("kr100"):
            ui = self.ui()
            ui.prep_edition = "kr102"
            ui.finish_prepare()
        self.assertEqual(ui.edition, "kr102")
        self.assertIn("kr102", ui.message)
        self.assertEqual((es_prepare.save_dir_of(self.root / "editions/kr102", "ULKS46236") / "SD.BIN").read_bytes(), b"save")
        self.assertEqual(ui.save_of(), es_prepare.save_file(self.root / "editions/kr102", "ULKS46236"))

    def test_the_old_update_folder_keeps_the_window_from_opening_the_game_itself(self):
        make_tpa(self.root / "update/DATA.TPA", [1])
        cfg = es_main.load_config(self.root)
        self.assertIn("kr102", es_main.update_notice(self.root, cfg))
        self.assertTrue((self.root / "update/DATA.TPA").exists())
        self.assertEqual(es_main.startup_action(True, back_to_launcher=True), "launcher")


if __name__ == "__main__":
    unittest.main()
