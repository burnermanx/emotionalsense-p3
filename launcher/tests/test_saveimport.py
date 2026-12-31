"""Save import: synthetic data only. The decryption cases need the patched tool in ES_PSPDECRYPT."""

from __future__ import annotations

import os
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import es_main  # noqa: E402
import es_prepare  # noqa: E402
import es_saveimport as si  # noqa: E402

TOOL = os.environ.get("ES_PSPDECRYPT")
EXE = "pspdecrypt.exe" if os.name == "nt" else "pspdecrypt"
PLAIN = bytes(range(256)) * 59 + bytes(216)     # 15320


def sfo(folder: str, params: int = 0x41, mac: bytes = bytes(16)) -> bytes:
    entry = b"SD.BIN".ljust(13, b"\0") + mac + bytes(3)
    items = [("SAVEDATA_DIRECTORY", 0x0204, folder.encode() + b"\0", 64),
             ("SAVEDATA_FILE_LIST", 0x0004, entry.ljust(3168, b"\0"), 3168),
             ("SAVEDATA_PARAMS", 0x0004, bytes([params]).ljust(128, b"\0"), 128)]
    keys, data, index = b"", b"", b""
    for name, fmt, value, room in items:
        index += struct.pack("<HHIII", len(keys), fmt, len(value), room, len(data))
        keys += name.encode() + b"\0"
        data += value.ljust(room, b"\0")
    keys = keys.ljust((len(keys) + 3) & ~3, b"\0")
    at = 20 + len(index)
    return b"\x00PSF" + struct.pack("<IIII", 0x101, at, at + len(keys), len(items)) + index + keys + data


class Base(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.root = Path(td.name)
        self.data = self.root / "data"
        self.kit = self.root / "kit"
        self.src = self.root / "src"
        self.src.mkdir()
        (self.kit / "bin").mkdir(parents=True)
        (self.kit / "manifest.json").write_text("{}")
        (self.kit / "target.json").write_text('{"tools": {"pspdecrypt": "bin/%s"}}' % EXE)
        self.target = es_prepare.save_file(self.data, "ULKS46236")
        self.target.parent.mkdir(parents=True)
        self.target.write_bytes(b"old")

    def put(self, save: bytes, folder: str = "ULKS46236", **kw):
        (self.src / "SD.BIN").write_bytes(save)
        (self.src / "PARAM.SFO").write_bytes(sfo(folder, **kw))

    def run_import(self, source=None):
        return si.import_save(self.data, "kr100", source or self.src, self.kit)

    def refused(self):
        with self.assertRaises(si.SaveImportError) as c:
            self.run_import()
        self.assertEqual(self.target.read_bytes(), b"old")
        return str(c.exception)


class TestImport(Base):
    def test_plain_save_keeps_every_backup(self):
        self.put(PLAIN)
        first = self.run_import()
        self.assertEqual((self.target.read_bytes(), first.read_bytes()), (PLAIN, b"old"))
        (self.src / "PARAM.SFO").unlink()                       # plain and exact: no SFO needed
        second = self.run_import(self.src / "SD.BIN")           # within the same second
        self.assertNotEqual(first, second)
        self.assertEqual(first.read_bytes(), b"old")

    def test_command_line(self):
        self.put(PLAIN)
        cli = ["--data", str(self.data), "--kit", str(self.kit), "--import-save", str(self.src)]
        with mock.patch.dict(os.environ), mock.patch.object(tempfile, "tempdir"):     # main() points TMPDIR at the data folder
            self.assertEqual(es_main.main(cli), 0)
        self.assertEqual(self.target.read_bytes(), PLAIN)

    def test_refusals_keep_the_current_save(self):
        self.refused()                                          # nothing there
        self.put(PLAIN[:-1])
        self.refused()                                          # wrong size
        self.put(PLAIN, folder="ULJM05836")
        self.refused()                                          # another disc id
        self.put(PLAIN + bytes(16))
        (self.src / "PARAM.SFO").write_bytes(sfo("ULKS46236")[:40])
        self.refused()                                          # truncated SFO
        (self.src / "PARAM.SFO").unlink()
        self.refused()                                          # encrypted without it

    def test_a_failure_in_the_swap_keeps_the_old_save(self):
        self.put(PLAIN)
        with mock.patch.object(si.os, "replace", side_effect=OSError("disk full")):
            self.refused()
        self.assertEqual([p.name for p in self.target.parent.iterdir()], ["SD.BIN"])


class TestScreen(Base):
    def test_the_manage_row(self):
        import es_gui
        self.put(PLAIN)
        ui = es_gui.Ui(self.data, self.kit)
        host = mock.Mock(running=None)
        host.ask_save.return_value = str(self.src / "SD.BIN")
        ui.screen = "manage"
        ui.sel["manage"] = [r for r, _ in ui.manage_items()].index("import_save")
        host.confirm.return_value = False
        ui.key("ok", host)
        self.assertEqual(self.target.read_bytes(), b"old")
        host.confirm.return_value = True
        ui.key("ok", host)
        self.assertEqual(self.target.read_bytes(), PLAIN)
        ui.frame()
        host.running = mock.Mock(poll=mock.Mock(return_value=None))
        host.ask_save.reset_mock()
        ui.key("ok", host)
        host.ask_save.assert_not_called()


@unittest.skipUnless(TOOL, "ES_PSPDECRYPT is not set")
class TestDecrypt(Base):
    def setUp(self):
        super().setUp()
        # two editions with different keys, as on a real installation: only the MAC says which one fits
        import es_edition
        self.elfs = []
        for key in ("kr100", "us100"):
            module = es_edition.edition_dir(self.data, key) / "module"
            module.mkdir(parents=True)
            secret = os.urandom(16)
            (self.root / f"{key}.key").write_bytes(secret)          # --savedata-encrypt takes the file's first 16 bytes
            (module / "eboot.raw.elf").write_bytes(os.urandom(4096) + secret + os.urandom(64))
            self.elfs.append(self.root / f"{key}.key")
        shutil.copy2(TOOL, self.kit / "bin" / EXE)

    def encrypt(self, mode: int, elf: int) -> tuple:
        (self.root / "plain").write_bytes(PLAIN)
        p = subprocess.run([str(Path(TOOL).resolve()), "--savedata-encrypt", "plain", "--mode", str(mode), "--elf",
                            str(self.elfs[elf]), "-o", "enc"], cwd=self.root, capture_output=True, text=True, check=True)
        return (self.root / "enc").read_bytes(), bytes.fromhex(p.stdout.split()[-1])

    def test_modes_and_both_keys(self):
        for mode, params in ((1, 0x01), (3, 0x21), (5, 0x41)):
            for elf in (0, 1):
                with self.subTest(mode=mode, elf=elf):
                    enc, mac = self.encrypt(mode, elf)
                    self.assertEqual(len(enc), len(PLAIN) + 16)
                    self.target.write_bytes(b"old")
                    self.put(enc, params=params, mac=mac)
                    self.run_import()
                    self.assertEqual(self.target.read_bytes(), PLAIN)

    def test_wrong_mac(self):
        enc, mac = self.encrypt(5, 0)
        self.put(enc, mac=bytes([mac[0] ^ 1]) + mac[1:])
        self.refused()


if __name__ == "__main__":
    unittest.main()
