#!/usr/bin/env python3
"""Step 4b (item 3, SD.BIN): what the code says about the save, per edition, without any save of that edition.
The HLE writes the guest's own buffer to SD.BIN (hle_djmax.c, SavedataInitStart); the buffer is a RAM region of the module's
.data. This finds, in each executable, the function that sets the buffer size (the immediate 0x3BD8 = 15320 bytes, the size of the
KR save), the RAM addresses that function builds, the XOR-key setup (lui 0x8B1C) and the distances between the tables inside the
region, and compares the functions with the KR ones. Output: a table on stdout."""
import json, sys
from common import *
import sig

EDS = ["kr100", "jp101", "us101d", "us200", "kr102", "us101u"]
SAVE_SIZE = 0x3BD8


def main():
    imgs = {e: sig.Image(e) for e in EDS}
    kr = imgs["kr100"]
    ks = [k for k, w in enumerate(kr.text[:kr.text_size // 4]) if (w >> 26) in (0x0D, 0x09) and (w & 0xFFFF) == SAVE_SIZE][0] * 4
    kf = kr.func_containing(ks)
    kw = kr.func_words(kf)
    kstrict, kloose, krefs = sig.analyse(kw, kr.starts[kf])
    print(f"KR: function {kr.starts[kf]:#x} ({len(kw)} words) holds the size {SAVE_SIZE:#x}; refs it builds: {sorted({hex(v) for _, v in krefs})}")
    for e in EDS:
        im = imgs[e]
        sites = [k * 4 for k, w in enumerate(im.text[:im.text_size // 4]) if (w >> 26) in (0x0D, 0x09) and (w & 0xFFFF) == SAVE_SIZE]
        out = []
        for s in sites:
            f = im.func_containing(s)
            w = im.func_words(f)
            st, lo, rf = sig.analyse(w, im.starts[f])
            out.append((im.starts[f], len(w), "identical bytes" if st == kstrict else ("same length" if len(w) == len(kw) else "different length"),
                        sorted({hex(v) for _, v in rf})))
        keys = []
        for k, w in enumerate(im.text[:im.text_size // 4]):
            if w >> 26 == 0x0F and (w & 0xFFFF) == 0x8B1C:
                nxt = [im.text[k + d] for d in (1, 2, 3) if (im.text[k + d] >> 26) in (0x0D, 0x09)]
                keys.append((hex(k * 4), [hex(x & 0xFFFF) for x in nxt][:1]))
        print(e, "size sites:", out, "| XOR-key lui sites:", len(keys), "low halves:", sorted({k[1][0] for k in keys if k[1]}))


def tables():
    """The initial (disc) bytes of the song table, mode table and item words in each executable, compared with KR's at the mapped
    address (match.json from s3_match.py). Counts only."""
    m = json.loads((OUT / "match.json").read_text())
    kr = sig.Image("kr100")
    spec = {"song table (100 songs x 5 styles x 3 levels x 10 B)": (0x130EC8, 15000), "mode table": (0x134960, 0x44),
            "item bitmap + keys head": (0x1349A4, 36)}
    for ed in ("jp101", "us101d", "us200", "kr102", "us101u"):
        im = sig.Image(ed)
        rows = {r["addr"]: r["target"] for r in m["editions"][ed]["rows"] if r["kind"] == "data" and r["target"]}
        for n, (a, ln) in spec.items():
            ka, ta = kr.read(a, ln), im.read(rows.get(a, 0), ln)
            if not ka or not ta:
                print(ed, n, "not in the file image (bss or unmapped)")
                continue
            recs = ln // 10 if ln == 15000 else ln // 4
            step = 10 if ln == 15000 else 4
            same = sum(ka[i * step:(i + 1) * step] == ta[i * step:(i + 1) * step] for i in range(recs))
            print(f"{ed}: {n}: {same} of {recs} records equal to KR")


if __name__ == "__main__":
    import json
    tables()
    main()
