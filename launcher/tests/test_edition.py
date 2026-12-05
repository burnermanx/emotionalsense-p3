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

    def test_supported_editions_and_the_rest_are_refused(self):
        self.assertEqual(es_edition.require_supported(sfo("ULKS46236", "1.08", "01.00")).key, "kr100")
        es_i18n.set_language("en")
        for s in (sfo("ULJM05836", "1.01", "01.00"), sfo("ULUS10538", "2.00", "02.00"), sfo("ULKS46236", "1.01", "01.02")):
            with self.assertRaises(es_edition.EditionError) as c:
                es_edition.require_supported(s)
            self.assertIn("not supported yet", str(c.exception))
        with self.assertRaises(es_edition.EditionError) as c:
            es_edition.require_supported(sfo("ULKS46236", "9.99", "09.99"))
        self.assertIn("does not know", str(c.exception).replace("not a version of DJMAX Portable 3 the launcher knows", "does not know"))

    def test_a_disc_of_another_edition_than_the_wanted_one_is_refused(self):
        es_i18n.set_language("en")
        self.assertEqual(es_edition.require_supported(sfo("ULKS46236", "1.08", "01.00"), "kr100").key, "kr100")
        with self.assertRaises(es_edition.EditionError) as c:
            es_edition.require_supported(sfo("ULKS46236", "1.08", "01.00"), "jp")
        self.assertIn("kr100", str(c.exception))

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

    def test_the_three_disc_ids(self):
        self.assertEqual(es_edition.DISC_IDS, ("ULJM05836", "ULKS46236", "ULUS10538"))


if __name__ == "__main__":
    unittest.main()
