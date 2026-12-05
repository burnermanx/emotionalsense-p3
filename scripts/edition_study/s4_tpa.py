#!/usr/bin/env python3
"""Step 4a (item 3): the TPA containers of every edition: header, entries (name hash, size, offset), the first 16 bytes of each entry
(magic/count of a sub-package) and a SHA-1 of each entry's data. Everything goes to ~/es-v0/<ed>/tpa.json; nothing of it is
published. Compare with s4_compare.py."""
import hashlib, json, sys
from common import *
import es_pipeline

FILES = ("PSP_GAME/INSDIR/DATA.TPA", "PSP_GAME/INSDIR/STREAMI.TPA", "PSP_GAME/INSDIR/STREAMS.TPA", "PSP_GAME/USRDIR/STREAMV.TPA")


def scan(read, size):
    h = read(0, 12)
    magic, w2, total = struct.unpack("<III", h)
    count = w2 >> 16
    tb = read(12, 16 * count)
    ents = []
    for i in range(count):
        hh, sz, off, z = struct.unpack_from("<IIII", tb, 16 * i)
        e = {"hash": hh, "size": sz, "off": off, "w3": z}
        ents.append(e)
    for e in ents:
        if e["off"] + e["size"] > size:
            e["bad"] = True
            continue
        e["head"] = read(e["off"], 16).hex()
        s = hashlib.sha1()
        left, o = e["size"], e["off"]
        while left:
            b = read(o, min(left, 8 << 20)); s.update(b); o += len(b); left -= len(b)
        e["sha1"] = s.hexdigest()
    return {"magic": magic, "w2": w2, "total": total, "size": size, "count": count, "entries": ents}


def do(ed):
    src, kind = EDITIONS[ed]
    out = {}
    if kind == "iso":
        iso = es_pipeline.Iso9660(GAMES / src)
        ents = {e.path: e for e in iso.walk()}
        for n in FILES:
            if n in ents:
                e = ents[n]
                out[n] = scan(lambda o, c, e=e: iso._read(e.lba * 2048 + o, c), e.size)
        iso.close()
    else:
        p = GAMES / src / "DATA.TPA"
        with open(p, "rb") as f:
            out["DATA.TPA"] = scan(lambda o, c: (f.seek(o), f.read(c))[1], p.stat().st_size)
    (ed_dir(ed) / "tpa.json").write_text(json.dumps(out))
    print(ed, {k: (v["count"], v["size"]) for k, v in out.items()}, flush=True)


if __name__ == "__main__":
    for ed in (sys.argv[1:] or EDITIONS):
        do(ed)
