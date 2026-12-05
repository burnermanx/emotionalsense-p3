#!/usr/bin/env python3
"""Step 7: turns ~/es-v0/match.json into the markdown tables of docs/editions.md (totals per edition, per-address table)."""
import collections, json
from common import *

m = json.loads((OUT / "match.json").read_text())
EDS = list(m["editions"])
NAME = {"jp101": "JP 1.01", "us101d": "US 1.00 (disc)", "us200": "US PSN 2.00", "kr102": "KR 1.02 (PBOOT)", "us101u": "US 1.01 (PBOOT)"}


def cls(r):
    s, d = r["status"], r["detail"]
    if "call-context differs" in d:
        return "review"
    if s in ("unique", "context", "stable", "unique(same)", "unique(shift)"):
        return "unique"
    if s == "stable+conflict":
        return "unique"          # kept by every function that uses it but one aligned insn differs: noted in the table
    if s == "order":
        return "ambiguous"
    if s in ("similar", "bracket", "callees"):
        return "approx"
    return "none"


def totals():
    print("| Edition | wraps (18) | code addresses | data addresses | struct offsets | total unique | ambiguous | approximate | review | none |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for ed in EDS:
        rows = m["editions"][ed]["rows"]
        c = collections.Counter(cls(r) for r in rows)
        by = collections.Counter((r["kind"], cls(r)) for r in rows)
        def k(kind):
            n = sum(v for (kk, _), v in by.items() if kk == kind)
            u = by[(kind, "unique")]
            return f"{u}/{n}"
        print(f"| {NAME[ed]} | {k('wrap')} | {k('text')} | {k('data')} | {k('off')} | {c['unique']} | {c['ambiguous']} | {c['approx']} | {c['review']} | {c['none']} |")
    print(f"\nTotal host addresses and offsets measured: {len(m['editions'][EDS[0]]['rows'])} (18 wraps).")


def functions():
    print("| Edition | functions | identical bytes, unique | identical bytes, told apart by callees | identical bytes, several candidates (link order) | similar | bracketed or by callees | no match |")
    print("|---|---|---|---|---|---|---|---|")
    for ed in EDS:
        f = m["editions"][ed]["funcs"]
        print(f"| {NAME[ed]} | {m['editions'][ed]['n_target_funcs']} | {f.get('unique', 0)} | {f.get('context', 0)} | {f.get('order', 0) + f.get('ambiguous', 0)} | {f.get('similar', 0)} | {f.get('bracket', 0) + f.get('callees', 0)} | {f.get('none', 0)} |")


def detail():
    print("| KR 1.00 | kind | " + " | ".join(NAME[e] for e in EDS) + " |")
    print("|---|---|" + "---|" * len(EDS))
    idx = {ed: {(r["addr"], r["kind"]): r for r in m["editions"][ed]["rows"]} for ed in EDS}
    for row in m["rows"]:
        key = (row["addr"], row["kind"])
        cells = []
        for ed in EDS:
            r = idx[ed][key]
            c = cls(r)
            t = f"`{r['target']:#x}`" if r["target"] is not None and r["kind"] != "off" else ("same" if r["kind"] == "off" and r["target"] else "-")
            tag = {"unique": "", "ambiguous": " (ambiguous)", "approx": " (approx.)", "review": " (review)", "none": " (none)"}[c]
            if r["status"] == "stable+conflict":
                tag = " (see note)"
            cells.append(t + tag if c != "none" else f"none ({r['status']})")
        print(f"| `{row['addr']:#x}` | {row['kind']} | " + " | ".join(cells) + " |")


if __name__ == "__main__":
    import sys
    {"totals": totals, "functions": functions, "detail": detail}[sys.argv[1]]()
