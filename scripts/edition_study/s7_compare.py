#!/usr/bin/env python3
"""Step 6 (items 3 and 5): compares the TPA containers of the editions (tpa.json of s4_tpa.py) and prints the ~PSP header facts. Prints tables; keeps nothing in the repo."""
import json, sys, struct, collections
from common import *
import sig

EDS = ["kr100", "jp101", "us101d", "us200"]
FILES = ["DATA.TPA", "STREAMI.TPA", "STREAMS.TPA", "STREAMV.TPA"]


def load(ed):
    return {k.split("/")[-1]: v for k, v in json.loads((OUT / ed / "tpa.json").read_text()).items()}


def table(a, b, name):
    ea = {e["hash"]: e for e in a["entries"]}
    eb = {e["hash"]: e for e in b["entries"]}
    com = set(ea) & set(eb)
    same_sz = sum(ea[h]["size"] == eb[h]["size"] for h in com)
    same_sha = sum(ea[h].get("sha1") == eb[h].get("sha1") for h in com)
    same_head = sum(ea[h].get("head", "")[:8] == eb[h].get("head", "")[:8] for h in com)     # magic word of a sub-package
    ib = sum(ea[h]["size"] for h in com if ea[h].get("sha1") == eb[h].get("sha1"))
    return {"identical_bytes_pct_of_A": round(100 * ib / max(1, sum(e["size"] for e in a["entries"])), 1), "A": len(ea), "B": len(eb), "common": len(com), "onlyA": len(set(ea) - set(eb)), "onlyB": len(set(eb) - set(ea)),
            "same_size": same_sz, "identical": same_sha, "same_magic": same_head}


def main():
    T = {e: load(e) for e in EDS}
    print("== headers (magic, count, total+12==size)")
    for e in EDS:
        print(e, {k: (hex(v["magic"]), v["count"], v["total"] + 12 == v["size"]) for k, v in T[e].items()})
    for f in FILES:
        print("== ", f, "vs KR 1.00")
        for e in EDS[1:]:
            print(f"  {e:7}", table(T["kr100"][f], T[e][f], f))
    print("== DATA.TPA, US 1.01 disc vs US PSN 2.00:", table(T["us101d"]["DATA.TPA"], T["us200"]["DATA.TPA"], "x"))
    print("== DATA.TPA, JP vs US 1.01 disc:", table(T["jp101"]["DATA.TPA"], T["us101d"]["DATA.TPA"], "x"))
    print("== entries by sub-package magic in DATA.TPA (KR):", collections.Counter(e.get("head", "")[:8] for e in T["kr100"]["DATA.TPA"]["entries"]).most_common(4))
    # updates
    print("== updates")
    for upd, base in (("kr102", "kr100"), ("us101u", "us101d")):
        U = load(upd)["DATA.TPA"]
        B = T[base]["DATA.TPA"]
        eb = {e["hash"]: e for e in B["entries"]}
        rows = [(e["hash"] in eb, e["size"] - eb[e["hash"]]["size"] if e["hash"] in eb else None) for e in U["entries"]]
        print(f"  {upd}: header {hex(U['magic'])} count {U['count']} total+12==size {U['total'] + 12 == U['size']}; hashes found in the {base} disc: {sum(r[0] for r in rows)} of {len(rows)}; size deltas {[r[1] for r in rows]}")
    ku, uu = load("kr102")["DATA.TPA"], load("us101u")["DATA.TPA"]
    print("  update US vs update KR:", table(uu, ku, "u"))
    print("  update US entries vs US PSN 2.00 disc:", table(uu, T["us200"]["DATA.TPA"], "u"))
    print("  update US vs JP disc:", table(uu, T["jp101"]["DATA.TPA"], "u"))


def headers():
    """~PSP header facts of the six executables (allegrexrecomp info: header only, no keys needed)."""
    import subprocess
    for ed in EDITIONS:
        f = OUT / ed / ("EBOOT.BIN" if (OUT / ed / "EBOOT.BIN").exists() else "DATA.PSP")
        out = subprocess.run([str(RECOMP), "info", str(f)], capture_output=True, text=True).stdout
        d = {l.split()[0]: " ".join(l.split()[1:]) for l in out.splitlines() if l.startswith(("  module", "  version", "  elf size", "  entry", "  psp size"))}
        print(ed, f.name, d)


if __name__ == "__main__":
    main()
    headers()
