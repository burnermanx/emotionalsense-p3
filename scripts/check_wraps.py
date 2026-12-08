#!/usr/bin/env python3
"""check_wraps.py <gen dir> <game/editions/key.h> [...]: every function the host wraps (ES_FN_ in the table)
must have no call in the file that defines it, or the linker's --wrap never sees that call (round 58).
Prints "<table>: <addr> <name> defined in <file>, N call(s) there" for each failure and exits 1; reads no game data
beyond the generated C. With a gen dir that has no such function it only reports it as absent."""
import re
import sys
from pathlib import Path


def check(gen: Path, table: Path):
    bad, absent = [], []
    for m in re.finditer(r"^#define ES_FN_(\w+)\s+([0-9A-Fa-f]+)", table.read_text(), re.M):
        name, addr = m[1], m[2].upper().zfill(8)
        d = re.compile(r"^void psp_func_%s\(void\)\s*\{" % addr, re.M)
        c = re.compile(r"\bpsp_func_%s\s*\(\s*\)\s*;" % addr)
        files = [f for f in sorted(gen.glob("djmax_*.c")) if d.search(f.read_text(errors="replace"))]
        if not files:
            absent.append((name, addr))
            continue
        for f in files:
            n = len(c.findall(f.read_text(errors="replace")))
            if n:
                bad.append((name, addr, f.name, n))
    return bad, absent


if __name__ == "__main__":
    if len(sys.argv) < 3 or len(sys.argv) % 2 == 0:
        sys.exit(__doc__)
    rc = 0
    for gen, tab in zip(sys.argv[1::2], sys.argv[2::2]):
        bad, absent = check(Path(gen), Path(tab))
        for name, addr in absent:
            print(f"{tab}: {addr} {name} is not defined in {gen}")
        for name, addr, f, n in bad:
            print(f"{tab}: {addr} {name} defined in {f}, {n} call(s) there")
        if bad or absent:
            rc = 1
    sys.exit(rc)
