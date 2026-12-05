#!/usr/bin/env python3
"""Step 11 (round 46b, item 4): what the update's DATA.TPA replaces. For each update entry: its position in the disc's DATA.TPA
(index only, no name hash printed), size delta, item count of the sub-package (word 1 >> 16 of the entry head, as in the TPA
header), and whether the same entry exists, byte for byte, in the other editions' DATA.TPA. Counts and sizes only."""
import json
from common import *

L = lambda e: json.loads((OUT / e / "tpa.json").read_text())
disc = {"kr102": "kr100", "us101u": "us101d"}
D = "PSP_GAME/INSDIR/DATA.TPA"
others = {e: {x["hash"]: x for x in L(e)[D]["entries"]} for e in ("kr100", "jp101", "us101d", "us200")}
cnt = lambda h: int.from_bytes(bytes.fromhex(h)[4:8], "little") >> 16
for u, b in disc.items():
    B = L(b)[D]["entries"]
    bi = {e["hash"]: i for i, e in enumerate(B)}
    print(f"{u}: {len(L(u)['DATA.TPA']['entries'])} entries (disc has {len(B)})")
    for k, e in enumerate(L(u)["DATA.TPA"]["entries"]):
        i = bi[e["hash"]]
        o = {n: ("same bytes" if v[e["hash"]]["sha1"] == e["sha1"] else "differs") if e["hash"] in v else "absent" for n, v in others.items() if n != b}
        print(f"  #{k}: disc entry {i}, {B[i]['size']} -> {e['size']} B ({e['size'] - B[i]['size']:+d}), items {cnt(B[i]['head'])} -> {cnt(e['head'])}, vs other editions {o}")
