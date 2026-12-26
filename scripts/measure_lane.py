#!/usr/bin/env python3
"""measure_lane.py <run dir>...: does each quad of the lane find its draw, and how far from its true place is it shown?

Reads lane.txt (EMOTIONALSENSE_LANE_LOG), hfps.txt (EMOTIONALSENSE_HFPS_LOG with EMOTIONALSENSE_HFPS_LOG_ALL=1) and phase.txt
(EMOTIONALSENSE_PHASE_LOG) of one run. The true place comes from a straight line through the song's clock over 31 frames."""
import collections, statistics as st, sys

GUEST = 1001 / 60000 * 1000            # ms per guest vblank


def load(d):
    K, N, U, M, P = {}, collections.defaultdict(list), collections.defaultdict(dict), collections.defaultdict(dict), []
    for l in open(d + "/lane.txt"):
        f = l.split()
        if f[0] == "K" and len(f) == 6: K[int(f[1])] = dict(us=int(f[2]), ms=int(f[3]), el=float(f[4]), per=float(f[5]))
        elif f[0] == "N" and len(f) == 16:
            N[int(f[1])].append(dict(zip(("d0", "d1", "cap", "spd", "tpb", "line", "clip", "x0", "y0", "x1", "y1"), map(float, f[5:])), va=int(f[2], 16), kind=f[3], part=int(f[4])))
    for l in open(d + "/hfps.txt"):
        f = l.split()
        if f[0] == "U" and len(f) == 16:
            U[int(f[1])][int(f[15], 16)] = dict(x0=float(f[3]), y0=float(f[4]), x1=float(f[5]), y1=float(f[6]), sy=float(f[8]), lane=int(f[9]), grow=int(f[14]))
        elif f[0] == "M" and len(f) == 10: M[int(f[1])][int(f[2], 16)] = tuple(map(float, f[3:9])) + (int(f[9]),)
    for l in open(d + "/phase.txt"):
        f = l.split()
        if f[0] == "P" and len(f) in (8, 9): P.append((int(f[3]), float(f[4]), float(f[8]) if len(f) == 9 else 0.0))
    return K, N, U, M, P


def rect(n, dt):
    """the quad's edges when the song's tick is dt later than in the frame it was drawn in"""
    px = n["spd"] * 48 / n["tpb"]
    if n["kind"] != "H": return n["y0"] + dt * px, n["y1"] + dt * px
    b, t, c = n["line"] - (n["d0"] - dt) * px, n["line"] - (n["d1"] - dt) * px, n["cap"]
    y0, y1 = ((t, t + c), (t + c, b - c), (b - c, b))[n["part"]]
    return (max(y0, 0), max(y1, 0)) if n["part"] == 0 else (min(max(y0, 0), n["clip"]), min(max(y1, 0), n["clip"]))


def pct(v, q): return sorted(v)[min(len(v) - 1, int(len(v) * q))] if v else 0.0


def main(d):
    K, N, U, M, P = load(d)
    vbs, link, form = sorted(K), collections.Counter(), []
    for vb in vbs:
        for n in N[vb]:
            form += [abs(a - b) for a, b in zip(rect(n, 0), (n["y0"], n["y1"]))]
            u = U.get(vb + 1, {}).get(n["va"])
            if vb + 1 not in U: k = "frame without a journal"
            elif not u: k = "thin or outside" if n["y1"] - n["y0"] < .5 or n["y1"] <= 0 else "NOT FOUND"
            else: k = ("" if max(abs(u[c] - n[c]) for c in ("x0", "y0", "x1", "y1")) < .07 else "OTHER RECTANGLE, ") + ("marked" if n["va"] in M.get(vb + 1, {}) else "not marked")
            link[n["kind"], k] += 1
    print("== %s: %d frames, %d quads, speeds %s, formula max error %.4f px" % (d.split("/")[-1], len(vbs), sum(map(len, N.values())), sorted({round(n["spd"], 2) for v in N.values() for n in v})[:8], max(form)))
    print("  draws:", ", ".join("%s %s %d" % (*k, v) for k, v in sorted(link.items())))
    fit = {}
    for i, c in enumerate(vbs):
        w = vbs[max(0, i - 15):i + 16]
        if len(w) < 20 or w[-1] - w[0] > 40 or len({round(K[v]["per"], 5) for v in w}) > 1 or any(K[a]["ms"] == K[b]["ms"] for a, b in zip(w, w[1:])): continue
        x, y = [K[v]["ms"] - K[c]["ms"] for v in w], [K[v]["el"] for v in w]
        mx, my = st.fmean(x), st.fmean(y)
        s = sum((a - mx) * (b - my) for a, b in zip(x, y)) / sum((a - mx) ** 2 for a in x)
        fit[c] = my - s * mx - K[c]["el"], s         # the clock's own error at the frame, ticks per ms
    err, late, frames, bad, moving, far = collections.defaultdict(list), [], set(), set(), collections.defaultdict(list), []
    for j, phi, mvb in P:
        vb = j - 1
        if phi < 0 or vb not in fit: continue
        off, s = fit[vb]
        chg = len({n["spd"] for v in (vb - 1, vb, vb + 1) for n in N.get(v, ())}) > 1
        frames.add((j, phi))
        for n in N[vb]:
            u, m = U[j].get(n["va"]), M[j].get(n["va"])
            if not u: continue
            ago = (K[vb]["us"] / 1000 - K[vb]["ms"])
            if m:
                at = off + s * (m[6] / 1000 - K[vb]["ms"] + mvb * GUEST)
                got = [max(m[4], min(y + m[5] * mvb, h)) for y, h in ((m[0], m[2]), (m[1], m[3]))]
                late.append(phi * GUEST - (m[6] / 1000 - K[vb]["ms"] + mvb * GUEST))
            else:                                   # guessed: drawn as if the frame were for the moment it was finished
                at = off + s * phi * GUEST
                got = [u["y0"] + (u["sy"] * phi if u["grow"] in (0, 1, 3) else 0), u["y1"] + (u["sy"] * phi if u["grow"] in (0, 2, 3) else 0)]
            want = rect(n, at)
            stop = n["line"] - (n["cap"] if n["kind"] == "H" and n["part"] == 1 else 0)
            if (n["d0"] >= 0 if n["kind"] == "H" else n["y1"] <= n["line"]) and want[1] > stop: continue       # held at the line until the game judges it
            if want[1] - want[0] < .5: continue
            e = max(abs(a - b) for a, b in zip(got, want))
            (moving if chg else err)[n["kind"] + str(n["part"])].append(e)
            if e > 2 and not chg: bad.add((j, phi)); far.append((j, n["kind"], n["part"], [round(x, 1) for x in (*got, *want)]))
    a = [e for v in err.values() for e in v]
    if a:
        print("  shown: error median %.3f px, p99 %.3f, max %.2f; presents with something over 2 px: %d of %d (%.1f %%)" % (st.median(a), pct(a, .99), max(a), len(bad), len(frames), 100 * len(bad) / len(frames)))
        for t, x in (("", err), ("speed changing ", moving)):
            for k, v in sorted(x.items()): print("    %s%s: %d, median %.3f, over 0.5 px %.2f %%, over 2 px %.2f %%" % (t, k, len(v), st.median(v), 100 * sum(e > .5 for e in v) / len(v), 100 * sum(e > 2 for e in v) / len(v)))
        if far and late: print("    over 2 px:", far[:6])
    if late:
        t, steps, back = None, [], []
        for j, phi, mvb in P:
            m = next(iter(M[j].values()), None) if phi >= 0 else None
            now = m[6] / 1000 + mvb * GUEST if m else None
            if now and t and now - t < 100:
                steps.append(now - t)
                if now < t - .01: back.append(j)
            t = now
        print("  against the delay of the guessed lane: mean %+.2f ms; song time between presents: median %.2f ms, p1 %.2f, p99 %.2f, sd %.2f, steps back %d of %d %s" % (st.fmean(late), st.median(steps), pct(steps, .01), pct(steps, .99), st.pstdev(steps), len(back), len(steps), back[:8]))
    fp = sum((u["lane"] or u["grow"]) != 0 and a not in {n["va"] for n in N[j - 1]} for j in U if j - 1 in N for a, u in U[j].items())
    print("  other things moved as if they were notes: %d draws" % fp)


if __name__ == "__main__":
    for d in sys.argv[1:]: main(d.rstrip("/"))
