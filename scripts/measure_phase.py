#!/usr/bin/env python3
"""Monotonicity and step stability of the high fps lane phase from EMOTIONALSENSE_PHASE_LOG (round 42e).

The lane position of a present is (position of its journal's frame) + step x phase, so in guest vblanks it moves on as
T = journal vblank + phase. Presents in a row must never have T go back, and T should advance by the time between the
two presentations (from `S` lines, present_wait) over the guest vblank period. Reports in px of 480x272 (--vy px/vblank).
Usage: measure_phase.py phase.log [--vy 3.6] [--skip N]   (reads only the file named)"""
import sys, argparse, statistics as st
ap = argparse.ArgumentParser(); ap.add_argument("log"); ap.add_argument("--vy", type=float, default=3.6)
ap.add_argument("--skip", type=int, default=0, help="presents to drop at the start"); a = ap.parse_args()
P, S = [], {}
for l in open(a.log):
    f = l.split()
    if f[0] == "P": P.append((int(f[1]), int(f[2]), int(f[3]), float(f[4]), int(f[5]), f[6] if len(f) > 6 else "?", int(f[7]) if len(f) > 7 else 0))
    elif f[0] == "S": S[int(f[1])] = int(f[2])
ALL = P[a.skip:]
# Round 42e2: raw presents (phase -1) inside the run of extrapolated ones. A raw run with an extrapolated present on both sides, at most
# 8 presents long, is "in motion"; its T is the guest vblank it shows (phase 0). T over ALL presents must not go back either.
RAW = {}; MID = 0; TB = 0; worst = 0.0; first = last = None
ext = [i for i, p in enumerate(ALL) if p[3] >= 0]
if ext:
    first, last = ext[0], ext[-1]
    i = first
    while i <= last:
        if ALL[i][3] < 0:
            j = i
            while ALL[j][3] < 0: j += 1
            for p in ALL[i:j]: RAW[p[5]] = RAW.get(p[5], 0) + 1
            if j - i <= 8: MID += j - i
            i = j
        else: i += 1
    prevT = None
    for p in ALL[first:last + 1]:
        T = p[2] + p[3] if p[3] >= 0 else float(p[6])
        if p[6] and p[3] < 0 and prevT is not None and T < prevT - 1e-6: TB += 1; worst = max(worst, prevT - T)
        if p[3] >= 0 and prevT is not None and T < prevT - 1e-6: TB += 1; worst = max(worst, prevT - T)
        prevT = T
    n = last - first + 1; nr = sum(RAW.values())
    print(f"presents between the first and last extrapolated: {n}, raw: {nr} ({100*nr/n:.1f} %), raw in short runs (in motion): {MID} ({100*MID/n:.1f} %), by reason: {RAW}")
    print(f"T going back counting the raw ones (T = guest vblank shown): {TB}, worst {worst:.2f} vblank = {worst*a.vy:.1f} px")
P = [p for p in ALL if p[3] >= 0]
VB = 16683.0
back = 0; steps = []; errs = []
prev = None
for p in P:
    T = p[2] + p[3]
    if prev and p[0] == prev[0] + 1:               # consecutive presents only
        d = T - prevT
        steps.append(d)
        if d < -1e-6: back += 1
        if p[0] in S and prev[0] in S:
            steps[-1] = (d, (S[p[0]] - S[prev[0]]) / VB)
    prev, prevT = p, T
mono = [s if not isinstance(s, tuple) else s[0] for s in steps]
print(f"presents with a phase: {len(P)}, pairs: {len(mono)}, going back: {back} ({100*back/max(1,len(mono)):.2f} %)")
if mono:
    print(f"step of T per present: mean {st.mean(mono):.3f} vblank, stdev {st.pstdev(mono):.3f} = {st.pstdev(mono)*a.vy:.2f} px, min {min(mono):.3f} = {min(mono)*a.vy:.2f} px, max {max(mono):.3f}")
# error against what the screen did: step of T minus the real time between two presentations
e = [(s[0] - s[1]) for s in steps if isinstance(s, tuple)]
if e:
    print(f"T step minus screen step (present_wait): mean {st.mean(e):+.3f} vblank, stdev {st.pstdev(e):.3f} = {st.pstdev(e)*a.vy:.2f} px, |max| {max(map(abs,e)):.3f} = {max(map(abs,e))*a.vy:.2f} px (n={len(e)})")
    # pairs where the lane goes back relative to the screen's own time: dT < 0 or the screen step differs by > 1 px
    bad = sum(1 for x in e if abs(x) * a.vy > 1.0)
    print(f"pairs whose step differs from the screen's by more than 1 px: {bad} ({100*bad/len(e):.1f} %)")
