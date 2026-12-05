"""Shared bits of the edition study (round 46). Reads the player's discs (read-only), writes only under
~/es-v0/<edition>/. Nothing derived from the game is ever written inside the repo."""
import json, os, struct, sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "launcher"))
OUT = Path(os.environ.get("ES_V0", Path.home() / "es-v0"))
GAMES = Path(os.environ.get("ES_ORIGINAL", REPO / "original_game"))
PSPDECRYPT = Path(os.environ.get("ES_PSPDECRYPT", REPO / "work/tools/pspdecrypt/pspdecrypt"))  # PBOOT updates need the patched build (docs/editions.md)
RECOMP = REPO / "build/psprecomp/tools/allegrexrecomp/allegrexrecomp"

# name -> (source, kind). kind iso = a disc; pbp = an update folder holding PBOOT.PBP + DATA.TPA
EDITIONS = {
    "kr100": ("DJ Max Portable 3 (Korea) (En,Ko).iso", "iso"),
    "kr102": ("DJ Max Portable 3 (Korea) (v1.02) (Update)/ULKS46236", "pbp"),
    "jp101": ("DJ Max Portable 3 (Japan).iso", "iso"),
    "us101d": ("DJ Max Portable 3 (USA).iso", "iso"),
    "us101u": ("DJ Max Portable 3 (USA) (v1.01) (Update)/ULUS10538", "pbp"),
    "us200": ("DJ Max Portable 3 (USA-PSN)-decrypted.iso", "iso"),
}


def ed_dir(ed):
    d = OUT / ed
    d.mkdir(parents=True, exist_ok=True)
    return d


def elf_segments(b):
    """PT_LOAD list of (vaddr, offset, filesz, memsz) of an ELF."""
    phoff = struct.unpack_from("<I", b, 28)[0]
    phentsize, phnum = struct.unpack_from("<HH", b, 42)
    out = []
    for i in range(phnum):
        t, o, va, _pa, fs, ms = struct.unpack_from("<6I", b, phoff + i * phentsize)
        if t == 1:
            out.append((va, o, fs, ms))
    return out


def load_elf(ed):
    """(bytes, segments) of the relocated ELF of an edition."""
    b = (OUT / ed / "eboot.elf").read_bytes()
    return b, elf_segments(b)
