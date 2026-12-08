"""scripts/check_wraps.py: a wrapped function called inside the file that defines it is reported (round 58). Synthetic C only."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import check_wraps  # noqa: E402


class CheckWraps(unittest.TestCase):
    def run_case(self, body: str):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            (td / "djmax_funcs_000.c").write_text(body)
            (td / "t.h").write_text("#define ES_FN_HOOK  00001000   /* x */\n")
            return check_wraps.check(td, td / "t.h")

    def test_a_call_in_the_defining_file_is_reported(self):
        bad, absent = self.run_case("void psp_func_00001000(void) {\n}\nvoid psp_func_00002000(void) {\n    psp_func_00001000();\n}\n")
        self.assertEqual(bad, [("HOOK", "00001000", "djmax_funcs_000.c", 1)])

    def test_alone_in_its_file_is_clean(self):
        bad, absent = self.run_case("void psp_func_00001000(void) {\n    return;\n}\n")
        self.assertEqual((bad, absent), ([], []))


if __name__ == "__main__":
    unittest.main()
