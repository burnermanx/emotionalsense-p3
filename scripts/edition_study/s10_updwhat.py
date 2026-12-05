#!/usr/bin/env python3
"""Step 10 (round 46b, item 4): which code is specific to the PBOOT updates. A function of the update (masked bytes, sig.py) is
'update code' when the other update has the same bytes (so it is not regional) and neither 1.00 disc of that pair has it
(KR 1.02: not in KR 1.00 nor US 1.00; US 1.01: not in US 1.00 nor KR 1.00). Prints counts, sizes, address clusters and how many of
the host's 74 addresses fall inside such functions. Counts only; nothing is kept in the repo."""
import collections, json
from common import *
import s3_match as M, hostaddrs


def clusters(starts, ends, gap=0x400):
    out = []
    for s, e in sorted(zip(starts, ends)):
        if out and s - out[-1][1] <= gap:
            out[-1][1] = max(out[-1][1], e); out[-1][2] += 1
        else:
            out.append([s, e, 1])
    return out


E = {e: M.Ed(e) for e in ("kr100", "us101d", "kr102", "us101u")}
H = {e: set(E[e].strict) for e in E}
kr = E["kr100"]
addrs = sorted({(a["addr"], a["kind"]) for a in hostaddrs.collect(kr.img.text_size, 0x140000)})
for upd, other, d1, d2 in (("kr102", "us101u", "kr100", "us101d"), ("us101u", "kr102", "us101d", "kr100")):
    u = E[upd]
    sel = [i for i in range(len(u.img.starts)) if u.strict[i] in H[other] and u.strict[i] not in H[d1] and u.strict[i] not in H[d2]]
    sel_any = [i for i in range(len(u.img.starts)) if u.strict[i] not in H[d1]]
    sz = sum(len(u.img.func_words(i)) * 4 for i in sel)
    cl = clusters([u.img.starts[i] for i in sel], [u.img.ends[i] for i in sel])
    print(f"{upd}: functions {len(u.img.starts)}; not in {d1} at all {len(sel_any)}; update code (same bytes in {other}, absent from both 1.00 discs) {len(sel)} functions, {sz} bytes, {len(cl)} clusters (gap 1 KB)")
    print("  biggest clusters (start, end, functions):", [(hex(a), hex(b), n) for a, b, n in sorted(cl, key=lambda c: -(c[1] - c[0]))[:12]])
    # new relative to the same-region base: how many are tiny leaf/other
    sizes = sorted(len(u.img.func_words(i)) * 4 for i in sel)
    print("  function sizes (bytes) min/median/max:", sizes[0], sizes[len(sizes) // 2], sizes[-1])
    hot = collections.Counter()
    for i in sel:
        for w in u.img.func_words(i):
            if w >> 26 == 3:
                j = u.img.fn_of.get((w & 0x3FFFFFF) << 2)
                if j is not None and j not in sel:
                    hot[u.img.starts[j]] += 1
    print("  most-called functions outside the set:", [(hex(a), n) for a, n in hot.most_common(6)])
    selset = set(sel)
    # the data a kr100 address range tells: KR 1.00 -> update, host addresses by function
    fm = M.match_funcs(kr if upd == "kr102" else E["us101d"], u)
    base = kr if upd == "kr102" else E["us101d"]
    hit = []
    for a, k in addrs:
        if k in ("wrap", "text") and base is kr:
            i = kr.img.func_containing(a)
            if i >= 0 and fm[i][1] is not None and fm[i][1] in selset:
                hit.append(hex(a))
    print("  host text/wrap addresses of KR 1.00 whose function maps into the update code:", hit if base is kr else "(US base: see s3 table)")

# are the 178 update functions also in the newer builds (JP 1.01, PSN 2.00)?
for other in ("jp101", "us200"):
    Eo = M.Ed(other)
    Ho = set(Eo.strict)
    u = E["kr102"]
    sel = [i for i in range(len(u.img.starts)) if u.strict[i] in H["us101u"] and u.strict[i] not in H["kr100"] and u.strict[i] not in H["us101d"]]
    n = sum(u.strict[i] in Ho for i in sel)
    b = sum(len(u.img.func_words(i)) * 4 for i in sel if u.strict[i] in Ho)
    print(f"update code also with identical bytes in {other}: {n} of {len(sel)} functions, {b} bytes")
