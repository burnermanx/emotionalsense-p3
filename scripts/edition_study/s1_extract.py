#!/usr/bin/env python3
"""Step 1 of the edition study: per edition, read PARAM.SFO / file table / TPA headers from the disc,
decrypt the executable (pspdecrypt, a separate process), relocate it (launcher/es_prxreloc) and write
everything to ~/es-v0/<edition>/. Usage: s1_extract.py [edition ...]"""
import hashlib, json, subprocess, sys
from common import *
import es_pipeline, es_prxreloc


def tpa_info(f_read, size):
    h = f_read(0, 12)
    magic, w2, total = struct.unpack("<III", h)
    count = w2 >> 16
    return {"magic": hex(magic), "w2": hex(w2), "count": count, "total": total, "size": size,
            "total_plus_12_eq_size": total + 12 == size}


def decrypt(src, ed, tag, extra=()):
    d = ed_dir(ed)
    raw = d / (tag + ".raw.elf")
    r = subprocess.run([str(PSPDECRYPT), *extra, str(src), "-o", str(raw)], capture_output=True, text=True)
    (d / (tag + ".pspdecrypt.log")).write_text(r.stdout + r.stderr)
    data = raw.read_bytes() if raw.exists() else b""
    if data[:4] != b"\x7fELF":
        return {"ok": False, "log": (r.stdout + r.stderr)[-300:]}
    out, st = es_prxreloc.relocate(data)
    (d / (tag + ".elf")).write_bytes(out)
    return {"ok": True, "relocs": st, "elf_sha256": hashlib.sha256(out).hexdigest(), "elf_size": len(out)}


def do(ed):
    src, kind = EDITIONS[ed]
    d = ed_dir(ed)
    info = {"edition": ed, "kind": kind}
    p = GAMES / src
    if kind == "iso":
        iso = es_pipeline.Iso9660(p)
        ents = {e.path: e for e in iso.walk()}
        info["files"] = {k: {"lba": e.lba, "size": e.size} for k, e in ents.items() if not e.is_dir}
        sfo = es_pipeline.parse_sfo(iso.read_file(ents["PSP_GAME/PARAM.SFO"]))
        info["sfo"] = sfo
        eb = iso.read_file(ents["PSP_GAME/SYSDIR/EBOOT.BIN"])
        (d / "EBOOT.BIN").write_bytes(eb)
        info["eboot_magic"] = eb[:4].hex()
        info["eboot_size"] = len(eb)
        info["eboot_sha256"] = hashlib.sha256(eb).hexdigest()
        for n in ("PSP_GAME/INSDIR/DATA.TPA", "PSP_GAME/STREAMI/STREAMS.TPA", "PSP_GAME/USRDIR/STREAMV.TPA",
                  "PSP_GAME/INSDIR/STREAMI.TPA"):
            if n in ents:
                e = ents[n]
                info.setdefault("tpa", {})[n] = tpa_info(lambda o, c, e=e: iso._read(e.lba * 2048 + o, c), e.size)
                hdr = tpa_info(lambda o, c, e=e: iso._read(e.lba * 2048 + o, c), e.size)
                (d / (n.split("/")[-1] + ".head")).write_bytes(
                    iso._read(e.lba * 2048, 12 + 16 * hdr["count"]))
        for n in ents:                                   # small system files: sizes only (in files) + a copy of OPNSSMP
            if n.startswith("PSP_GAME/SYSDIR/") and n != "PSP_GAME/SYSDIR/EBOOT.BIN" and ents[n].size < 4 << 20:
                (d / "sysdir").mkdir(exist_ok=True)
                (d / "sysdir" / n.split("/")[-1]).write_bytes(iso.read_file(ents[n]))
        iso.close()
        info["decrypt"] = decrypt(d / "EBOOT.BIN", ed, "eboot")
        if not info["decrypt"]["ok"] and eb[:4] == b"\x7fELF":     # a disc whose EBOOT is not encrypted
            out, st = es_prxreloc.relocate(eb)
            (d / "eboot.elf").write_bytes(out)
            (d / "eboot.raw.elf").write_bytes(eb)
            info["decrypt"] = {"ok": True, "plain": True, "relocs": st, "elf_sha256": hashlib.sha256(out).hexdigest()}
    else:
        pbp = p / "PBOOT.PBP"
        tpa = p / "DATA.TPA"
        b = pbp.read_bytes()
        offs = struct.unpack_from("<8I", b, 8) + (len(b),)
        names = ("PARAM.SFO", "ICON0.PNG", "ICON1.PMF", "PIC0.PNG", "PIC1.PNG", "SND0.AT3", "DATA.PSP", "DATA.PSAR")
        info["pbp_parts"] = {n: offs[i + 1] - offs[i] for i, n in enumerate(names)}
        (d / "DATA.PSP").write_bytes(b[offs[6]:offs[7]])
        sfo = es_pipeline.parse_sfo(b[offs[0]:offs[1]])
        info["sfo"] = sfo
        info["eboot_magic"] = b[offs[6]:offs[6] + 4].hex()
        info["decrypt"] = decrypt(d / "DATA.PSP", ed, "eboot")
        info["data_psp_size"] = offs[7] - offs[6]
        info["files"] = {"DATA.TPA": {"size": tpa.stat().st_size}}
        with open(tpa, "rb") as f:
            info["tpa"] = {"DATA.TPA": tpa_info(lambda o, c: (f.seek(o), f.read(c))[1], tpa.stat().st_size)}
            hdr = info["tpa"]["DATA.TPA"]
            f.seek(0)
            (d / "DATA.TPA.head").write_bytes(f.read(12 + 16 * hdr["count"]))
    (d / "info.json").write_text(json.dumps(info, indent=1, default=str))
    print(ed, info.get("sfo", {}).get("DISC_ID", "-"), info.get("sfo", {}).get("DISC_VERSION", "-"),
          info.get("sfo", {}).get("APP_VER", "-"), info["decrypt"])


if __name__ == "__main__":
    for ed in (sys.argv[1:] or EDITIONS):
        do(ed)
