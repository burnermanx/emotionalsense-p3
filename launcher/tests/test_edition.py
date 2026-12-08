"""Run: python3 -m unittest discover launcher/tests"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import es_edition  # noqa: E402
import es_i18n  # noqa: E402
import es_main  # noqa: E402


def sfo(i, v, a):
    return {"DISC_ID": i, "DISC_VERSION": v, "APP_VER": a}


class Edition(unittest.TestCase):
    def test_every_edition_is_found_by_its_sfo(self):
        for e in es_edition.EDITIONS.values():
            self.assertEqual(es_edition.identify(sfo(e.disc_id, e.disc_version, e.app_ver)), e)

    def test_every_edition_is_supported_and_an_unknown_one_is_refused(self):
        self.assertEqual(es_edition.require_supported(sfo("ULKS46236", "1.08", "01.00")).key, "kr100")
        self.assertEqual(es_edition.require_supported(sfo("ULUS10538", "1.01", "01.00")).key, "us100")
        self.assertEqual(es_edition.require_supported(sfo("ULUS10538", "2.00", "02.00")).key, "us200")
        self.assertEqual(es_edition.require_supported(sfo("ULJM05836", "1.01", "01.00")).key, "jp")
        self.assertEqual(es_edition.require_supported(sfo("ULKS46236", "1.01", "01.02")).key, "kr102")
        self.assertEqual(es_edition.require_supported(sfo("ULUS10538", "1.00", "01.01")).key, "us101")
        es_i18n.set_language("en")
        with self.assertRaises(es_edition.EditionError) as c:
            es_edition.require_supported(sfo("ULKS46236", "9.99", "09.99"))
        self.assertIn("does not know", str(c.exception).replace("not a version of DJMAX Portable 3 the launcher knows", "does not know"))

    def test_a_disc_of_another_edition_than_the_wanted_one_is_refused(self):
        es_i18n.set_language("en")
        self.assertEqual(es_edition.require_supported(sfo("ULUS10538", "1.01", "01.00"), "us100").key, "us100")
        with self.assertRaises(es_edition.EditionError) as c:
            es_edition.require_supported(sfo("ULUS10538", "1.01", "01.00"), "kr100")
        self.assertIn("us100", str(c.exception))

    def test_force_does_not_skip_the_executable_check(self):
        """step_decrypt of the dev pipeline and of the launcher read the module's sha256 even with --force."""
        import es_prepare, es_pipeline
        for mod in (es_prepare, es_pipeline):
            src = Path(mod.__file__).read_text()
            i = src.index("check_executable(self.o.edition")
            self.assertNotIn("if not self.o.force", src[i - 120:i])

    def test_the_executable_hash_must_match(self):
        with self.assertRaises(es_edition.EditionError):
            es_edition.check_executable("kr100", b"not the game")

    def test_folders(self):
        self.assertEqual(es_edition.edition_dir(Path("/d"), "kr100"), Path("/d"))
        self.assertEqual(es_edition.edition_dir(Path("/d"), "jp"), Path("/d/editions/jp"))

    def test_game_command_names_the_edition_only_when_it_is_not_kr100(self):
        cfg = dict(es_main.CONFIG_DEFAULTS)
        self.assertNotIn("--edition", es_main.game_command(Path("/x/g"), Path("/d"), cfg)[0])
        argv = es_main.game_command(Path("/x/g"), Path("/d"), cfg, edition="jp")[0]
        self.assertEqual(argv[argv.index("--edition") + 1], "jp")

    def test_disc_lba_file(self):
        import tempfile
        from es_pipeline import IsoEntry
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            es_edition.write_disc_lba(td, "kr100")                      # the runtime has KR's: no file
            self.assertFalse((td / "disc_lba.txt").exists())
            es_edition.write_disc_lba(td, "us100")                      # no disc at hand: the retail layout
            self.assertIn("disc0:/PSP_GAME/USRDIR/STREAMV.TPA 465792", (td / "disc_lba.txt").read_text())
            ents = [IsoEntry("PSP_GAME/" + f, 100 + i, 5, False) for i, f in enumerate(es_edition.DISC_LBA_FILES)]
            es_edition.write_disc_lba(td, "us100", es_edition.lbas_of(ents))   # the player's own disc wins
            t = (td / "disc_lba.txt").read_text()
            self.assertIn("disc0:/PSP_GAME/INSDIR/DATA.TPA 100", t)
            self.assertIn("disc0:/PSP_GAME/USRDIR/STREAMV.TPA 103", t)
            es_edition.write_disc_lba(td / "x", "jp")                   # unknown layout and no disc: nothing
            self.assertFalse((td / "x" / "disc_lba.txt").exists())

    def test_the_kit_manifest_has_the_wraps_of_each_filled_table(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
        import make_manifest
        ed = make_manifest.build_manifest()["editions"]
        self.assertEqual(len(ed["kr100"]["wrap"]), 18)
        for key, e in es_edition.EDITIONS.items():     # the supported editions have a table the kit can build
            if e.supported:
                self.assertIn(key, ed)

    def test_the_updates_run_on_their_own_base_edition(self):
        self.assertEqual({k: e.base for k, e in es_edition.EDITIONS.items() if e.base}, {"kr102": "kr100", "us101": "us100"})
        self.assertTrue(es_edition.is_update("kr102") and not es_edition.is_update("us200"))
        for k in ("kr102", "us101"):    # the host table names the disc's edition (psp_io_set_disc_root)
            t = (Path(__file__).resolve().parents[2] / "game" / "editions" / f"{k}.h").read_text()
            self.assertIn(f'#define ES_DISC_EDITION "{es_edition.EDITIONS[k].base}"', t)

    def test_the_stamp_and_the_recompiler_carry_the_wrapped_functions(self):
        """A changed list of wrapped functions (or a new recompiler: psprecomp rev) must regenerate the C of a prepared edition."""
        import tempfile
        from unittest import mock
        import es_prepare
        with tempfile.TemporaryDirectory() as td:
            p = es_prepare.Preparer(es_prepare.PrepareOptions(iso=None, data_dir=Path(td), kit_dir=Path(td), edition="jp"))
            p.kit = mock.Mock()
            p.kit.manifest = {"version_full": "v", "psprecomp_rev": "r", "editions": {"jp": {"wrap": ["psp_func_0002D904", "psp_func_00001674"]}}}
            p.kit.target = {"name": "t"}
            st = p.launcher_stamp()
            self.assertEqual(st["wraps"], ["00001674", "0002D904"])
            p.kit.manifest["editions"]["jp"]["wrap"].append("psp_func_00055334")
            self.assertNotEqual(p.launcher_stamp(), st)
            p.kit.manifest["psprecomp_rev"] = "r2"      # a new recompiler: the stamp changes too
            self.assertNotEqual(p.launcher_stamp()["psprecomp"], st["psprecomp"])

    def test_the_three_disc_ids(self):
        self.assertEqual(es_edition.DISC_IDS, ("ULJM05836", "ULKS46236", "ULUS10538"))


if __name__ == "__main__":
    unittest.main()
