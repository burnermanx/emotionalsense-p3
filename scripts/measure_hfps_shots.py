#!/usr/bin/env python3
"""Proof by capture of the high fps lane (round 42c): where do the notes sit in three consecutive presents of one run?

Capture (the game; the images stay in the folder you give, they are the game's picture and never go in the repository):

  EMOTIONALSENSE_HIGH_FPS=on EMOTIONALSENSE_VK_PRESENT=direct EMOTIONALSENSE_HFPS_SHOT_EXTRA=both \\
  EMOTIONALSENSE_VK_PRESENT_SHOT=/tmp/shots/s:<vblank> EMOTIONALSENSE_SCRIPT=@scripts/score_max.script \\
  ./build/game/EmotionalSense-P3-game --data ~/es-dev --internal-scale native --fullscreen 1 --frames 1710 --verbose 2> log

It writes <prefix>_<k>_shown.ppm (what went to the screen) and <prefix>_<k>_raw.ppm (the guest's own newest frame at that moment),
k = 0..2, and the log lines "shot k: guest vblank, raw vblank, journal, phase ..." that this script reads. Then:

  measure_hfps_shots.py /tmp/shots/s log [--vy 3.587]

For each image the lane's vertical offset is found by correlating the row contrast profile of the lane columns with the first raw
frame (rows that are a band in all six images, the HUD's hollow box, are dropped). A shown image must sit at
raw(journal) + vy x phase, and show no more objects than the raw frame. Needs Pillow and numpy; reads only the files named."""
import re
import sys
import argparse

import numpy as np
from PIL import Image


def load(path, crop):
    im = Image.open(path).convert("RGB")
    if crop and im.size != (crop[2], crop[3]):          # the game already cuts the picture out when it can
        x, y, w, h = crop
        im = im.crop((x, y, x + w, y + h))
    return np.asarray(im, dtype=np.float32)


def contrast(img, x0, x1, y1):
    """Row contrast over the lane columns: how much a row differs from the rows 8 px above and below (bar lines and notes are thin
    bands, the lane's own gradient is smooth). Green channel."""
    g = img[:, x0:x1, 1]
    c = np.zeros(y1, dtype=np.float32)
    c[8:y1 - 8] = np.abs(g[8:y1 - 8] - 0.5 * (g[:y1 - 16] + g[16:y1])).mean(axis=1)
    return c


def groups(c, thr, gap=12):
    """Centres (contrast weighted) of the runs of rows above thr, runs closer than `gap` rows being one object."""
    out, cur = [], []
    for r in np.nonzero(c > thr)[0]:
        if cur and r - cur[-1] > gap:
            out.append(cur)
            cur = []
        cur.append(r)
    if cur:
        out.append(cur)
    return [float((np.array(g) * c[g]).sum() / c[g].sum()) for g in out]


def err_at(ref, p, s):
    a, b = (ref[: len(ref) - s], p[s:]) if s >= 0 else (ref[-s:], p[: len(p) + s])
    return float(((a - b) ** 2).mean())


def shift(ref, p, maxs):
    """How far `p` is below `ref`, in pixels (search +-maxs, a parabola for the fraction)."""
    bs = min(range(-maxs, maxs + 1), key=lambda s: err_at(ref, p, s))
    e0, e1, e2 = err_at(ref, p, bs - 1), err_at(ref, p, bs), err_at(ref, p, bs + 1)
    d = e0 - 2 * e1 + e2
    return bs + (0.5 * (e0 - e2) / d if d > 1e-9 else 0.0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("prefix")
    ap.add_argument("log")
    ap.add_argument("--vy", type=float, default=3.587, help="lane step, 480x272 pixels per guest vblank")
    ap.add_argument("--lane", default="0.40,0.58", help="lane columns as fractions of the picture width")
    ap.add_argument("--line", type=float, default=0.66, help="rows above this fraction of the height (the judgment line is below)")
    a = ap.parse_args()
    shots = []
    for ln in open(a.log, errors="replace"):
        m = re.search(r"shot (\d): guest vblank (\d+), raw vblank (\d+), journal (\d+), phase (-?[\d.]+), effects at ([\d.]+), shown at (\d+)x(\d+) "
                      r"\(picture (\d+)x(\d+) at (\d+),(\d+)\)", ln)
        if m:
            g = m.groups()
            shots.append((int(g[0]), int(g[2]), int(g[3]), float(g[4]), float(g[5]), int(g[6]), int(g[7]),
                          int(g[8]), int(g[9]), int(g[10]), int(g[11])))      # k, raw vblank, journal, phase, effects, ...
    if len(shots) < 3:
        sys.exit("no 'shot k:' lines in the log")
    shots = shots[-3:]
    pw, ph, px, py = shots[0][7], shots[0][8], shots[0][9], shots[0][10]
    f0, f1 = (float(v) for v in a.lane.split(","))
    x0, x1, y1 = int(pw * f0), int(pw * f1), int(ph * a.line)
    vy_px = a.vy * ph / 272.0
    prof = {}
    for t in range(3):
        prof[("raw", t)] = contrast(load(f"{a.prefix}_{t}_raw.ppm", None), x0, x1, y1)
        prof[("shown", t)] = contrast(load(f"{a.prefix}_{t}_shown.ppm", (px, py, pw, ph)), x0, x1, y1)
    thr = max(8.0, 0.25 * float(max(p.max() for p in prof.values())))
    static = np.all([p > thr for p in prof.values()], axis=0)
    mask = np.convolve(static.astype(np.float32), np.ones(41, np.float32), "same") > 0
    prof = {key: np.where(mask, 0.0, p).astype(np.float32) for key, p in prof.items()}
    ref = prof[("raw", 0)]
    maxs = int(2.6 * vy_px)
    off = {key: shift(ref, p, maxs) for key, p in prof.items()}
    objs = {key: groups(p, thr) for key, p in prof.items()}
    print(f"picture {pw}x{ph}, lane columns {x0}..{x1}, rows 0..{y1}; lane step {vy_px:.2f} px per guest vblank (x{ph / 272.0:.3f} of 480x272)")
    print(f"static rows dropped: {int(static.sum())}")
    print("\nimage    offset px  vblanks   objects")
    for key in sorted(prof):
        print(f"{key[0]:5s} {key[1]}  {off[key]:8.2f}  {off[key] / vy_px:7.3f}   {len(objs[key])} {[round(r) for r in objs[key]]}")
    # the lane's real step between two guest frames, from the raw captures (the formula --vy is what the game side tells the renderer)
    rawpos = {}
    for t, sh in enumerate(shots):
        rawpos[sh[1]] = off[("raw", t)]
    vbs = sorted(rawpos)
    vy_meas = (rawpos[vbs[-1]] - rawpos[vbs[0]]) / (vbs[-1] - vbs[0]) if len(vbs) > 1 else vy_px
    print(f"\nlane step: formula {vy_px:.2f} px per vblank, measured between the raw frames {vy_meas:.2f} px ({vy_meas / vy_px:.3f} of it)")
    print("\nshot raw_vb journal phase | expected(measured step)  shown   error px | error with the formula step | objects shown / raw(journal)")
    worst, dup = 0.0, 0
    for t, s in enumerate(shots):
        jv, phase = s[2], max(s[3], 0.0)
        # the journal's own raw frame may not be among the three: the nearest one, moved by the vblanks between them
        rt = min((abs(sh[1] - jv), tt) for tt, sh in enumerate(shots))[1]
        dv = jv - shots[rt][1]
        exp = off[("raw", rt)] + vy_meas * (phase + dv)
        exp_f = off[("raw", rt)] + vy_px * (phase + dv)
        err = off[("shown", t)] - exp
        worst = max(worst, abs(err))
        n_sh, n_raw = len(objs[("shown", t)]), len(objs[("raw", rt)])
        dup += n_sh > n_raw + 1
        print(f"{t}    {s[1]}     {jv}   {phase:6.3f} | {exp:8.2f}  {off[('shown', t)]:8.2f}  {err:8.2f} | {off[('shown', t)] - exp_f:8.2f} | {n_sh} / {n_raw}")
    print(f"\nlargest position error {worst:.2f} px ({worst / vy_px:.2f} vblank); shots with more objects than the raw frame (one may enter): {dup}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
