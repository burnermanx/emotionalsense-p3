#!/usr/bin/env python3
"""Step 9 (round 46b, item 2): code diff between two executables, by the signature matching of s3_match.py (function A -> function B).
Per pair: functions of A that are byte-identical in B (masked), changed (similar / bracketed / by callees), without a counterpart;
functions of B that no function of A claims ("new") and their size; the size delta explained by new, removed and changed ones.
Counts and sizes only. Usage: s9_updiff.py [A:B ...]   (default: the pairs of docs/editions.md section 9)"""
import collections, json, sys
from common import *
import s3_match as M

PAIRS = ["kr100:kr102", "us101d:us101u", "us101u:us200", "kr102:us101u", "kr102:us200", "kr102:jp101", "us101u:jp101", "kr100:us101d"]
SAME = ("unique", "context", "order")          # identical masked bytes


def words(e, i):
    return len(e.img.func_words(i))


def diff(a, b):
    fm = M.match_funcs(a, b)
    claimed = collections.defaultdict(int)
    for v in fm.values():
        if v[1] is not None:
            claimed[v[1]] += 1
    cnt = collections.Counter(v[0] for v in fm.values())
    same = [i for i, v in fm.items() if v[0] in SAME and a.strict[i] == b.strict[v[1]]]
    changed = [i for i, v in fm.items() if v[0] in ("similar", "bracket", "callees") or (v[0] in SAME and i not in set(same))]
    gone = [i for i, v in fm.items() if v[0] in ("none", "ambiguous")]
    new = [j for j in range(len(b.img.starts)) if j not in claimed]
    sw = lambda e, l: 4 * sum(words(e, i) for i in l)
    dchg = 4 * sum(words(b, fm[i][1]) - words(a, i) for i in changed if fm[i][1] is not None)
    r = {"A_funcs": len(a.img.starts), "B_funcs": len(b.img.starts), "A_text": 4 * len(a.img.text), "B_text": 4 * len(b.img.text),
         "identical": len(same), "identical_bytes": sw(a, same), "changed": len(changed), "changed_A_bytes": sw(a, changed), "changed_delta": dchg,
         "A_without_counterpart": len(gone), "A_without_bytes": sw(a, gone), "B_new": len(new), "B_new_bytes": sw(b, new),
         "status": dict(cnt), "new_addrs": [b.img.starts[j] for j in new], "changed_addrs": [(a.img.starts[i], b.img.starts[fm[i][1]]) for i in changed if fm[i][1] is not None]}
    return r


if __name__ == "__main__":
    eds, out = {}, {}
    for p in (sys.argv[1:] or PAIRS):
        x, y = p.split(":")
        for e in (x, y):
            eds.setdefault(e, M.Ed(e))
        r = diff(eds[x], eds[y])
        out[p] = r
        print(p, {k: v for k, v in r.items() if k not in ("new_addrs", "changed_addrs")}, flush=True)
    (OUT / "updiff.json").write_text(json.dumps(out))
