"""Bring a PSP or PPSSPP save into an edition. A PSP writes it encrypted; the recompiled game reads the plain buffer.

The decryption is `pspdecrypt --savedata` (packaging/pspdecrypt-savedata.patch), with the key read from the executable
prepared from the player's own disc. The current save is backed up first and replaced in one step.
"""

from __future__ import annotations

import os
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path
from typing import Optional

import es_build
import es_edition
import es_env
import es_prepare
from es_i18n import t
from es_pipeline import PipelineError, parse_sfo

SAVE_SIZE = 15320       # the game's buffer (0x3BD8 in every edition, docs/editions.md); a PSP's file is 16 bytes longer (the IV)
NAMES = ("SD.BIN.psp", "SD.BIN")        # the first: a PSP save the game itself set aside, so it is the one wanted
_TOOL_ERRORS = {2: "import.bad_sfo", 3: "import.no_key", 4: "import.bad_mac", 5: "import.bad_size"}


class SaveImportError(Exception):
    """The message is ready to show; nothing was changed."""


def ppsspp_dirs() -> list:
    """Where PPSSPP keeps its saves, the ones that exist."""
    home = Path.home()
    places = (home / ".config" / "ppsspp", home / ".var" / "app" / "org.ppsspp.PPSSPP" / "config" / "ppsspp",
              home / "Documents" / "PPSSPP")
    return [p / "PSP" / "SAVEDATA" for p in places if (p / "PSP" / "SAVEDATA").is_dir()]


def _find(source: Path) -> tuple:
    """(save file, its PARAM.SFO or None) from a save folder or the file in it."""
    if source.is_dir():
        sd = next((source / n for n in NAMES if (source / n).is_file()), None)
        if sd is None:
            raise SaveImportError(t("import.no_save", path=source))
    elif source.name in NAMES and source.is_file():
        sd = source
    else:
        raise SaveImportError(t("import.no_save", path=source))
    sfo = sd.with_name("PARAM.SFO")
    return sd, sfo if sfo.is_file() else None


def _check_game(sfo: Path, edition: str) -> None:
    try:
        with open(sfo, "rb") as f:
            info = parse_sfo(f.read(1 << 16))
        folder = str(info["SAVEDATA_DIRECTORY"])
    except (OSError, ValueError, KeyError, IndexError, struct.error) as e:
        raise SaveImportError(t("import.bad_sfo")) from e
    if not folder.startswith(es_edition.EDITIONS[edition].disc_id):
        raise SaveImportError(t("import.other_game", other=str(info.get("TITLE") or folder),
                                name=t("edition." + edition)))


def _decrypt(sd: Path, sfo: Path, data: Path, kit) -> bytes:
    # Editions share a disc id but not a key: give the tool every prepared executable, the MAC says which one fits.
    elfs = []
    for key in es_edition.EDITIONS:
        module = es_edition.edition_dir(data, key) / "module"
        elfs += [f for f in (module / "eboot.raw.elf", module / "eboot.elf") if f.is_file()]
    if not elfs:
        raise SaveImportError(t("main.game_missing"))
    try:
        tool = Path(es_build.Kit(Path(kit)).tool("pspdecrypt")).resolve()
        with tempfile.TemporaryDirectory() as td:
            # relative names: on Windows the tool's argv cannot carry every user name
            shutil.copyfile(sd, Path(td) / "in.bin")
            shutil.copyfile(sfo, Path(td) / "in.sfo")
            args = [str(tool), "--savedata", "in.bin", "--sfo", "in.sfo", "-o", "out.bin"]
            for i, f in enumerate(elfs):
                shutil.copyfile(f, Path(td) / f"{i}.elf")
                args += ["--elf", f"{i}.elf"]
            p = subprocess.run(args, cwd=td, env=es_env.child_env(), capture_output=True, timeout=60)
            if p.returncode:
                raise SaveImportError(t(_TOOL_ERRORS.get(p.returncode, "import.failed"), error=f"pspdecrypt {p.returncode}"))
            return (Path(td) / "out.bin").read_bytes()
    except (OSError, subprocess.TimeoutExpired, PipelineError, es_build.BuildError) as e:
        raise SaveImportError(t("import.failed", error=e)) from e


def import_save(data: Path, edition: str, source: Path, kit: Path) -> Optional[Path]:
    """Put the save at `source` (folder or file) in place of the edition's. Returns the backup of the old one, if any."""
    import es_main
    sd, sfo = _find(Path(source))
    if sfo:
        _check_game(sfo, edition)
    try:
        got = sd.stat().st_size
        if got == SAVE_SIZE and sd.name == "SD.BIN":     # already plain (a save of this program)
            plain = sd.read_bytes()
        elif got == SAVE_SIZE + 16:
            if not sfo:
                raise SaveImportError(t("import.need_folder"))
            plain = _decrypt(sd, sfo, Path(data), kit)
        else:
            raise SaveImportError(t("import.bad_size"))
    except OSError as e:
        raise SaveImportError(t("import.failed", error=e)) from e
    if len(plain) != SAVE_SIZE:
        raise SaveImportError(t("import.bad_size"))
    edata = es_edition.edition_dir(data, edition)
    disc = es_edition.EDITIONS[edition].disc_id
    target = es_prepare.save_file(edata, disc)
    tmp = target.with_name(target.name + ".import")
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        backup = es_main.backup_save(edata, disc) if target.is_file() else None
        with open(tmp, "wb") as f:
            f.write(plain)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, target)
    except OSError as e:
        tmp.unlink(missing_ok=True)
        raise SaveImportError(t("import.failed", error=e)) from e
    return backup
