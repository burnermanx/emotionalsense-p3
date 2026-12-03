#!/usr/bin/env python3
"""How well does the extrapolation of each unit at the end of a vblank agree with the real next frame? (round 42e3)

  measure_hfps_units.py <hfps.log> [--from VB --to VB] [--x0 270] [--tex 08bd33c0] [--tol 1.0]

Reads the planned units that the Vulkan renderer logs with EMOTIONALSENSE_HFPS_LOG=<file> EMOTIONALSENSE_HFPS_LOG_ALL=1 (one `U` line per unit: vblank,
texture, bounding box, step, lane, has_d, dx, dy, eff, grow) and, for each unit of the frame J inside the lane columns (x0 >= --x0, the
note texture only when --tex is given), draws it at phase 1 the way the presenter does (a lane unit by its step, both edges; a `grow` unit
only its moving edge; an effect or a unit without a step where it is) and compares the edges with the nearest unit of the frame J+1 (same
texture and columns, edges within 12 px, else the unit is gone or new and is not counted). Prints how many units, how many are off by
more than --tol px (480x272 pixels), the worst, the share of units that sat still while their match moved, and the worst few. Reads only the file named."""
import argparse
import collections


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("log")
    ap.add_argument("--from", dest="lo", type=int, default=0); ap.add_argument("--to", dest="hi", type=int, default=10**9)
    ap.add_argument("--x0", type=float, default=270.0); ap.add_argument("--tex", default=None)
    ap.add_argument("--tol", type=float, default=1.0); ap.add_argument("--top", type=int, default=5); ap.add_argument("--clamp", type=float, default=207.0)
    a = ap.parse_args()
    fr = collections.defaultdict(list)
    motion = {}
    for l in open(a.log):
        p = l.split()
        if p[0] == "F":
            motion[int(p[1])] = (float(p[3]), float(p[4]))
        elif p[0] == "U" and len(p) >= 15:
            v = int(p[1])
            if a.tex and p[2] != a.tex:
                continue
            x0, y0, x1, y1, sx, sy = map(float, p[3:9])
            if x0 < a.x0:
                continue
            fr[v].append(dict(x0=x0, y0=y0, x1=x1, y1=y1, sy=sy, lane=int(p[9]), eff=int(p[13]), grow=int(p[14]), tex=p[2]))
    errs, still = [], 0
    for v in sorted(fr):
        if not (a.lo <= v <= a.hi) or v + 1 not in fr or v not in motion or motion[v][0] <= 0.05:
            continue
        for u in fr[v]:
            ey0, ey1 = u["y0"], u["y1"]
            if u["lane"] and not u["eff"]:
                if u["grow"] == 1: ey0 += u["sy"]
                elif u["grow"] == 2: ey1 += u["sy"]
                elif u["grow"] == 3: ey0 += u["sy"]; ey1 = min(ey1 + u["sy"], a.clamp)
                else: ey0 += u["sy"]; ey1 += u["sy"]
            best = None
            for w in fr[v + 1]:
                if w["tex"] != u["tex"] or abs(w["x0"] - u["x0"]) > 1 or abs(w["x1"] - u["x1"]) > 1:
                    continue
                d = max(abs(w["y0"] - ey0), abs(w["y1"] - ey1))
                if best is None or d < best[0]:
                    best = (d, w)
            if best is None or best[0] > 12.0:
                continue
            errs.append((best[0], v, u["y0"], u["y1"], u["lane"], u["grow"], u["eff"], best[1]["y0"], best[1]["y1"]))
            still += best[0] > a.tol and not u["lane"]
    n = len(errs)
    bad = [e for e in errs if e[0] > a.tol]
    print(f"units {n}, off by more than {a.tol} px: {len(bad)} ({100.0 * len(bad) / max(n, 1):.2f} %), of those not moved by the lane model: {still}, worst {max((e[0] for e in errs), default=0):.2f} px")
    for e in sorted(errs, reverse=True)[:a.top]:
        print(f"   {e[0]:6.2f} px  vblank {e[1]}  y {e[2]:.1f}..{e[3]:.1f}  next frame y {e[7]:.1f}..{e[8]:.1f}  lane {e[4]} grow {e[5]} eff {e[6]}")


if __name__ == "__main__":
    main()
