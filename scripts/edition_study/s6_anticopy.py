#!/usr/bin/env python3
"""Step 5 (item 4): the anti-copy check (docs/anti-copy.md) in every edition. Maps the documented addresses by signature (s3_match),
finds the CRC32 constant and the timing constants inside the check function, and lists the disc layout the HLE has to answer
(LBA of each .TPA file, from the ISO's own directory) next to what psprecomp/src/hle/iofilemgr.c has fixed for KR."""
import json, sys
from common import *
import sig, s3_match as M

TEXT = {0x14868: "the timing check", 0x136BC: "check, scene 3 start", 0x138C4: "check, per frame", 0x5DE54: "main-loop caller",
        0x17338: "scene 3 start caller", 0x6FE34: "ms clock helper", 0x86178: "BeginRender (state consumer)", 0x86EB8: "state consumer 2"}
DATA = {0x130158: "result tracker", 0x13027C: "tracker state", 0x130304: "failure counter", 0x123A00: "state the renderer consumes"}
CRC_HI, CRC_LO = 0xB70C, 0x3A6D


def find_consts(im, f):
    w = im.func_words(f)
    r = []
    for k, x in enumerate(w):
        if x >> 26 == 0x0F and (x & 0xFFFF) == CRC_HI:
            r.append(("crc-hi", im.starts[f] + 4 * k))
        if x >> 26 in (0x0D, 0x09) and (x & 0xFFFF) == CRC_LO:
            r.append(("crc-lo", im.starts[f] + 4 * k))
    return r


def crc_const(im):
    """the 32-bit value the check compares the CRC with: the lui/addiu pair right before `beq $v0, reg` after the 2nd call
    following the raw-read ioctl (0x01F3....)."""
    n = im.text_size // 4
    for k, w in enumerate(im.text[:n]):
        if w >> 26 == 0x0F and (w & 0xFFFF) == 0x01F3:
            for d in range(4, 200):
                a, b, c = im.text[k + d], im.text[k + d + 1], im.text[k + d + 2]
                if a >> 26 == 0x0F and b >> 26 == 0x09 and c >> 26 == 4 and (c >> 21) & 31 == 2 and ((c >> 16) & 31) == (b >> 16) & 31:
                    return ((a & 0xFFFF) << 16) + sig.sext(b & 0xFFFF) & 0xFFFFFFFF
    return None


def disc_crcs(ed):
    """CRC32 of the first 512 bytes of the first sector of each .TPA, read from the edition's source."""
    import zlib, es_pipeline
    src, kind = EDITIONS[ed]
    if kind != "iso":
        return {}
    iso = es_pipeline.Iso9660(GAMES / src)
    ents = {e.path: e for e in iso.walk()}
    r = {n.split("/")[-1]: zlib.crc32(iso._read(ents[n].lba * 2048, 512)) for n in ents if n.endswith(".TPA")}
    iso.close()
    return r


def main(eds):
    for ed in ["kr100"] + eds:
        im = sig.Image(ed)
        c = crc_const(im)
        d = disc_crcs(ed)
        print(f"{ed}: CRC constant in code {'present' if c else 'absent (no raw-read ioctl)'}; equals CRC32 of the first 512 B of: {[n for n, v in d.items() if v == c] if c else '-'}")
    kr = M.Ed("kr100")
    kf = kr.img.func_containing(0x14868)
    print("KR check function:", hex(kr.img.starts[kf]), len(kr.img.func_words(kf)), "words")
    # whole-image search for the CRC constant (any function)
    for ed in ["kr100"] + eds:
        im = kr.img if ed == "kr100" else None
        t = M.Ed(ed) if ed != "kr100" else kr
        im = t.img
        hits = []
        for k, w in enumerate(im.text[:im.text_size // 4]):
            if w >> 26 == 0x0F and (w & 0xFFFF) == CRC_HI:
                hits.append(hex(4 * k))
        print(ed, "lui 0xB70C sites:", hits)
        if ed == "kr100":
            continue
        fm = M.match_funcs(kr, t)
        for a, n in TEXT.items():
            r = M.map_text(kr, t, fm, a)
            print(f"  {a:#08x} {n:32} {r[0]:10} {r[1] and hex(r[1])} {r[2]}")
        for a, n in DATA.items():
            r = M.map_data(kr, t, fm, a)
            print(f"  {a:#08x} {n:32} {r[0]:10} {r[1] and hex(r[1])} {r[2]}")
        # the check function: compare bytes
        st, j, sc = fm[kf]
        if j is not None:
            a, b = kr.an[kf][0], t.an[j][0]
            print("  check function:", st, "target", hex(t.img.starts[j]), "identical bytes" if a == b else f"{len(a)} vs {len(b)} words", find_consts(im, j))


if __name__ == "__main__":
    main(sys.argv[1:] or ["jp101", "us101d", "us200"])
