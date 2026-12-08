"""Which edition of DJMAX Portable 3 a disc (or an update) is, and where its data lives.

An edition is one executable: the host's addresses (game/editions/<key>.h) are tied to it. The key comes from
the PARAM.SFO (DISC_ID, DISC_VERSION, APP_VER) and, once the executable is decrypted, from the sha256 of the
decrypted module. The hashes only identify a build, like the DISC_ID does; they are not game content.

Only the editions with a host table (game/editions/<key>.h filled) are supported: kr100 (round 47), us100 and us200 (round 48), jp (round 49), kr102 and us101 (round 51, the updates).
The others are refused as "not supported yet"."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass(frozen=True)
class Edition:
    key: str
    disc_id: str
    disc_version: str
    app_ver: str
    sha256: str            # of the module `pspdecrypt` writes (eboot.raw.elf)
    supported: bool = False
    base: Optional[str] = None   # an update edition (PBOOT.PBP): the edition whose disc it runs on; its disc stays there


EDITIONS = {e.key: e for e in (
    Edition("kr100", "ULKS46236", "1.08", "01.00", "f5d44838f7a18e3b1685cc9f08104ce3c47b3d744e97a729fc8b411417a61f00", True),
    Edition("kr102", "ULKS46236", "1.01", "01.02", "c53324ce70c574db2cbef708c9dc641c8d6bd177aca8280228d06def6620204b", True, "kr100"),
    Edition("jp", "ULJM05836", "1.01", "01.00", "3ac64b0dfd3929b38af028228be5b12eaeb4f8a27107d36083ebc761006463c9", True),
    Edition("us100", "ULUS10538", "1.01", "01.00", "de8b32fe297041b9942a5f8bb824316ee5c8ad6dec637d59877e5880b9b0d7e5", True),
    Edition("us101", "ULUS10538", "1.00", "01.01", "5bb9028625197539ae119c86734121993d4a34a36ea2158f5077655ceb401950", True, "us100"),
    Edition("us200", "ULUS10538", "2.00", "02.00", "4b76e0c9abb6090a093e104d823518c40341439f69efd69c241a9f1bd67fe485", True),
)}
DEFAULT = "kr100"
DISC_IDS = tuple(sorted({e.disc_id for e in EDITIONS.values()}))


class EditionError(Exception):
    """The message is already translated (es_i18n)."""


def _t(key: str, **kw) -> str:
    import es_i18n
    return es_i18n.t(key, **kw)


def is_update(key: str) -> bool:
    return EDITIONS[key].base is not None


def identify(sfo: dict) -> Optional[Edition]:
    """The edition a PARAM.SFO (disc or PBOOT update) belongs to, or None."""
    for e in EDITIONS.values():
        if (sfo.get("DISC_ID"), str(sfo.get("DISC_VERSION")), str(sfo.get("APP_VER"))) == (e.disc_id, e.disc_version, e.app_ver):
            return e
    return None


def require_supported(sfo: dict, want: Optional[str] = None) -> Edition:
    """The supported edition of this SFO; EditionError (translated) for an unknown or not yet supported one,
    or (with `want`) for a disc that is another edition than the one being prepared."""
    e = identify(sfo)
    ident = f"{sfo.get('DISC_ID', '?')} {sfo.get('DISC_VERSION', '?')} / {sfo.get('APP_VER', '?')}"
    if e is None:
        raise EditionError(_t("err.edition_unknown", id=ident))
    if not e.supported:
        raise EditionError(_t("err.edition_unsupported", edition=e.key, id=ident))
    if want is not None and e.key != want:
        raise EditionError(_t("err.edition_mismatch", found=e.key, edition=want))
    return e


def check_key(key: str) -> Edition:
    """A key given on the command line: known and supported, else EditionError."""
    e = EDITIONS.get(key)
    if e is None:
        raise EditionError(_t("err.edition_unknown", id=key))
    if not e.supported:
        raise EditionError(_t("err.edition_unsupported", edition=key, id=key))
    return e


def check_executable(edition: str, module: bytes) -> None:
    """The decrypted module must be the one this edition's table was made for. Never skipped (not even by
    --force): a host built with the wrong table would patch the wrong functions."""
    if hashlib.sha256(module).hexdigest() != EDITIONS[edition].sha256:
        raise EditionError(_t("err.edition_exe", edition=edition))


def edition_dir(data: Path, key: str) -> Path:
    """The data folder of an edition: the root itself for kr100 (the player's files stay where they are),
    <root>/editions/<key> for the others; same layout inside (disc, module, gen, game, ms, es_scores.json, pack)."""
    return Path(data) if key == DEFAULT else Path(data) / "editions" / key


# The anti-copy check reads a raw sector at each container's start LBA (psprecomp iofilemgr.c). KR 1.00's are built into
# the runtime; every other edition gets <edition folder>/disc_lba.txt, written from the player's own disc's ISO9660
# directory, and (for a folder or an image that is not at hand) from these facts about the retail layouts.
DISC_LBA_FILES = ("INSDIR/DATA.TPA", "INSDIR/STREAMI.TPA", "INSDIR/STREAMS.TPA", "USRDIR/STREAMV.TPA")
KNOWN_LBA = {"us100": (54496, 151872, 185712, 465792), "us200": (54496, 431952, 151872, 465792)}


def write_disc_lba(edata: Path, key: str, lbas: Optional[dict] = None) -> None:
    """Write <edata>/disc_lba.txt. `lbas` maps "INSDIR/DATA.TPA" etc. to the disc's LBA (from the ISO directory); a
    missing file falls back to KNOWN_LBA. Nothing for kr100 (the runtime has them) or an unknown edition."""
    if key == DEFAULT:
        return
    known = dict(zip(DISC_LBA_FILES, KNOWN_LBA.get(key, ())))
    got = {f: (lbas or {}).get(f, known.get(f)) for f in DISC_LBA_FILES}
    if any(v is None for v in got.values()):
        return
    text = "# start LBA of the disc's containers (the anti-copy check reads one raw sector there)\n" + "".join(
        f"disc0:/PSP_GAME/{f} {got[f]}\n" for f in DISC_LBA_FILES)
    f = Path(edata) / "disc_lba.txt"
    f.parent.mkdir(parents=True, exist_ok=True)
    if not f.exists() or f.read_text() != text:
        f.write_text(text)


def lbas_of(entries) -> dict:
    """{"INSDIR/DATA.TPA": lba, ...} from Iso9660.walk() entries."""
    by = {e.path: e.lba for e in entries if not e.is_dir}
    return {f: by["PSP_GAME/" + f] for f in DISC_LBA_FILES if "PSP_GAME/" + f in by}
