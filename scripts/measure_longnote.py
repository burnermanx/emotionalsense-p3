#!/usr/bin/env python3
"""Where are the edges of the notes (heads, bodies, tails) of the 4th lane in an extrapolated present, against where the real frames put them?
(round 42e3). Reads the captures of one run of `EMOTIONALSENSE_HFPS_SHOT_EXTRA=both` (see measure_hfps_shots.py): <prefix>_<k>_shown.ppm,
<prefix>_<k>_raw.ppm, k = 0..2, and the "shot k:" lines of the log. The images are the game's picture: they stay in the folder you give.

  measure_longnote.py <prefix> <log> [--x0 276 --x1 282] [--ymax 180] [--lane-y0 3]

For each image the bright objects in a strip of columns of the lane (default x 276..282 of 480, the left part of the 4th lane, off the red
stripe of the note) are cut at the rows where the strip's luminance crosses 215; every crossing is an edge (up = dark to bright going down).
Two raw frames of consecutive guest vblanks give each edge's own step (the edge the lane clamps at 0 or at the bottom does not move; a pair
whose step is neither the lane's, 3 to 6.5 px, nor 0 is dropped, it was an edge that appeared, vanished or merged); the edge expected in a
shown image is that of the journal's vblank plus phase x step. Edges below --ymax (the judgment line is at 199 and the glow of a held head rises above it) are not looked at.
Prints, per shown image, each expected edge, the shown edge nearest of the same kind (within 8 px) and the error in 480x272 pixels
('missing' when none), then the worst error and how many were above 1 px. Needs Pillow and numpy; reads only the files named."""
import re
import sys
import argparse

import numpy as np
from PIL import Image

S = 4  # work at 4x of the 480x272 picture


def load(path, shown):
    im = Image.open(path).convert("RGB")
    if shown and im.size[0] == 1280 and im.size[1] == 800:
        im = im.crop((0, 37, 1280, 762))                # the picture inside the window (1280x800, 16:9 inside); the capture of the real
    return np.asarray(im.resize((480 * S, 272 * S), Image.LANCZOS), dtype=np.float32)


def edges(img, x0, x1, ymin, ymax):
    g = img[:, x0 * S:x1 * S, :].mean(axis=2).mean(axis=1)
    out = []
    for y in range(int(ymin * S), int(ymax * S) - 1):
        a, b = g[y], g[y + 1]
        if (a < 215) != (b < 215):
            t = (215 - a) / (b - a)
            out.append(((y + t) / S, 1 if b >= 215 else -1))
    return out


def pair(e0, e1, win=12.0):
    """(pos in the first, step to the second) for edges of the same kind, nearest within win px; only the first match of each."""
    res, used = [], set()
    for p0, k0 in e0:
        best = None
        for j, (p1, k1) in enumerate(e1):
            if k1 == k0 and j not in used and abs(p1 - p0) <= win and (best is None or abs(p1 - p0) < abs(e1[best][0] - p0)):
                best = j
        if best is not None:
            used.add(best)
            st = e1[best][0] - p0
            if abs(st) < 0.6 or 3.0 <= st <= 6.5:     # the lane's step or no step; anything else is an edge that was not the same one
                res.append((p0, k0, st))
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("prefix"); ap.add_argument("log")
    ap.add_argument("--x0", type=int, default=276); ap.add_argument("--x1", type=int, default=282)
    ap.add_argument("--ymax", type=float, default=180.0); ap.add_argument("--lane-y0", type=float, default=3.0)
    a = ap.parse_args()
    shots = {}
    for l in open(a.log):
        m = re.search(r"shot (\d): guest vblank (\d+), raw vblank (\d+), journal (\d+), phase ([\d.]+)", l)
        if m:
            k, g, r, j, ph = int(m[1]), int(m[2]), int(m[3]), int(m[4]), float(m[5])
            shots[k] = dict(raw=r, j=j, phase=ph)
    raws = {}
    for k, s in shots.items():
        raws[s["raw"]] = edges(load(f"{a.prefix}_{k}_raw.ppm", False), a.x0, a.x1, a.lane_y0, a.ymax)
    vbs = sorted(raws)
    base = next(((v, v + 1) for v in vbs if v + 1 in raws), None)
    if base is None:
        sys.exit("need raw frames of two consecutive vblanks among the captures")
    pr = pair(raws[base[0]], raws[base[1]])
    worst, bad, total, missing = 0.0, 0, 0, 0
    # two edges of one kind that the raw frames put within 6 px of each other (a note passing over a held head's glow) cannot be told apart in the image
    amb = {i for i, (p, k, _) in enumerate(pr) for j, (q, kk, _) in enumerate(pr) if i != j and k == kk and abs(p - q) < 6.0}
    for k in sorted(shots):
        s = shots[k]
        sh = edges(load(f"{a.prefix}_{k}_shown.ppm", True), a.x0, a.x1, a.lane_y0, a.ymax)
        print(f"shot {k}: journal {s['j']}, phase {s['phase']:.3f}")
        for i, (p0, kind, step) in enumerate(pr):
            if i in amb:
                continue
            exp = p0 + (s["j"] - base[0]) * step + s["phase"] * step
            if not (a.lane_y0 < exp < a.ymax):
                continue
            cand = [p for p, kk in sh if kk == kind and abs(p - exp) <= 8.0]
            total += 1
            if not cand:
                missing += 1; bad += 1
                print(f"   {'up' if kind > 0 else 'down'} expected {exp:7.2f} (step {step:5.2f}): missing")
                continue
            p = min(cand, key=lambda q: abs(q - exp)); err = p - exp
            worst = max(worst, abs(err)); bad += abs(err) > 1.0
            print(f"   {'up' if kind > 0 else 'down'} expected {exp:7.2f} (step {step:5.2f}): shown {p:7.2f}, error {err:+5.2f}")
    print(f"edges {total}, above 1 px or missing {bad} (missing {missing}), worst {worst:.2f} px")


if __name__ == "__main__":
    main()
