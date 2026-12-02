#!/usr/bin/env python3
"""Cadence of the opening (or any early part of the game) in PPSSPP, for comparison with
EMOTIONALSENSE_TRACE_VBDT. Round 44. Nothing from the game is written next to the repo.

  scripts/measure_opening_ppsspp.py ISO [--seconds 30] [--runs 2] [--out DIR] [--min-ms 30]

PPSSPP runs with a throw-away HOME/XDG (its config and memstick live in DIR, never in
~/.config/ppsspp), offscreen video and dummy audio. Debug logging (-d) makes
sceDisplayWaitVblank*() lines; the wall-clock time between two of them is the frame time
(PPSSPP paces the guest to 60 Hz, so a long frame is a long wall interval). Prints, per run,
the frames longer than --min-ms as `index dt_ms`; the index counts vblank waits from the first
one, like g_vblank_count. The logs stay in DIR (delete them after use: they contain game names).
"""
import argparse, os, re, subprocess, sys, tempfile

def run(iso, d, secs, n):
    home = os.path.join(d, "home")
    env = dict(os.environ, HOME=home, XDG_CONFIG_HOME=home + "/.config", XDG_DATA_HOME=home + "/.local/share",
               XDG_CACHE_HOME=home + "/.cache", SDL_VIDEODRIVER="offscreen", SDL_AUDIODRIVER="dummy")
    os.makedirs(home + "/.config", exist_ok=True)
    log = os.path.join(d, f"ppsspp{n}.log")
    try:
        subprocess.run(["PPSSPPSDL", "-d", f"--log={log}", "--windowed", iso], env=env, timeout=secs,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        pass
    t = []
    for l in open(log, errors="replace"):
        if "D[SCEDISP]" in l and "=sceDisplayWaitVblank" in l:
            m = re.match(r"(\d+):(\d+):(\d+)", l)
            t.append((int(m[1]) * 60 + int(m[2])) * 1000 + int(m[3]))
    return t

def main():
    a = argparse.ArgumentParser()
    a.add_argument("iso"); a.add_argument("--seconds", type=int, default=30); a.add_argument("--runs", type=int, default=2)
    a.add_argument("--out"); a.add_argument("--min-ms", type=int, default=30)
    o = a.parse_args()
    d = o.out or tempfile.mkdtemp(prefix="ppsspp-cadence-")
    os.makedirs(d, exist_ok=True)
    for n in range(o.runs):
        t = run(o.iso, d, o.seconds, n)
        long_ = [(i, t[i] - t[i - 1]) for i in range(1, len(t)) if t[i] - t[i - 1] > o.min_ms]
        print(f"run {n}: {len(t)} vblank waits; frames > {o.min_ms} ms: " + " ".join(f"{i}:{dt}" for i, dt in long_))
    print("logs in", d)

if __name__ == "__main__":
    main()
