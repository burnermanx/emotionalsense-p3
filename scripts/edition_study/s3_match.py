#!/usr/bin/env python3
"""Step 3 (item 2 of the round): for every address the host uses in KR 1.00 (hostaddrs.py) find its equivalent in each other
executable by signature. Writes ~/es-v0/match.json (full table) and prints the per-edition totals.

Function matching (KR function -> target function), in this order:
  unique   the masked bytes (sig.py "strict") occur in exactly one target function
  context  several targets have the same bytes; the callees' masked bytes tell them apart
  order    still several: the one that keeps the link order (the first one after the target of the nearest unique function before)
  similar  no identical function: best 3-gram Jaccard of the loose words >= 0.80 with a margin >= 0.05 to the second
  ambiguous(N) / none otherwise.
Addresses inside a function map through a difflib alignment of the loose words. Data addresses are found by what the code does with
them: every lui-built reference (sig.analyse) to the KR value is mapped to the target and the addresses read there vote.
Struct offsets are 'stable' when an aligned memory instruction of the same operation and registers keeps the immediate."""
import bisect, collections, difflib, hashlib, json, sys
from common import *
import sig, hostaddrs

KR = "kr100"


def h(words):
    return hashlib.sha1(struct.pack("<%dI" % len(words), *words)).digest()[:10]


class Ed:
    def __init__(self, ed):
        self.ed = ed
        self.img = sig.Image(ed)
        self.an = []
        for i in range(len(self.img.starts)):
            w = self.img.func_words(i)
            self.an.append(sig.analyse(w, self.img.starts[i]))
        self.strict = [h(a[0]) for a in self.an]
        self.index = collections.defaultdict(list)
        for i, k in enumerate(self.strict):
            self.index[k].append(i)
        # callees (jal targets -> function index) strict hashes in order
        self.ctx = []
        for i in range(len(self.img.starts)):
            c = []
            for w in self.img.func_words(i):
                if w >> 26 == 3:
                    j = self.img.fn_of.get((w & 0x3FFFFFF) << 2)
                    c.append(self.strict[j] if j is not None else b"?")
            self.ctx.append(tuple(c))
        self.sh = None

    def shingles(self):
        if self.sh is None:
            self.sh = []
            self.inv = collections.defaultdict(set)
            for i, a in enumerate(self.an):
                l = a[1]
                s = {hash(tuple(l[k:k + 3])) for k in range(max(1, len(l) - 2))}
                self.sh.append(s)
                for x in s:
                    self.inv[x].add(i)
        return self.sh


def match_funcs(kr, t):
    """KR function index -> (status, target index or None, detail)."""
    res = {}
    uniq_anchor = []                                    # (kr index, target index) of unique matches, for 'order'
    for i in range(len(kr.strict)):
        c = t.index.get(kr.strict[i], [])
        if len(c) == 1:
            res[i] = ("unique", c[0], 1.0)
            uniq_anchor.append((i, c[0]))
    anchors_k = [a for a, _ in uniq_anchor]
    for i in range(len(kr.strict)):
        if i in res:
            continue
        c = t.index.get(kr.strict[i], [])
        if c:
            c2 = [j for j in c if t.ctx[j] == kr.ctx[i]]
            if len(c2) == 1:
                res[i] = ("context", c2[0], 1.0)
                continue
            c = c2 or c
            p = bisect.bisect_right(anchors_k, i) - 1
            if p >= 0:
                after = [j for j in c if j > uniq_anchor[p][1]]
                if after and len(c) > 0:
                    first = min(after)
                    # the nearest candidate after the anchor wins only if the next anchor is after it too
                    q = p + 1
                    if q >= len(uniq_anchor) or first < uniq_anchor[q][1]:
                        res[i] = ("order", first, float(len(c)))
                        continue
            res[i] = ("ambiguous", None, float(len(c)))
            continue
        # fuzzy
        if len(kr.an[i][1]) < 8:
            res[i] = ("none", None, 0.0)
            continue
        t.shingles()
        a = {hash(tuple(kr.an[i][1][k:k + 3])) for k in range(max(1, len(kr.an[i][1]) - 2))}
        cnt = collections.Counter()
        for x in a:
            for j in t.inv.get(x, ()):
                cnt[j] += 1
        best = []
        for j, n in cnt.most_common(8):
            best.append((n / (len(a) + len(t.sh[j]) - n), j))
        best.sort(reverse=True)
        if best and best[0][0] >= 0.80 and (len(best) == 1 or best[0][0] - best[1][0] >= 0.05):
            res[i] = ("similar", best[0][1], round(best[0][0], 3))
        else:
            res[i] = ("none", None, round(best[0][0], 3) if best else 0.0)
    # bracket: between the targets of the nearest unique functions before and after, in link order
    good = sorted((i, v[1]) for i, v in res.items() if v[0] in ("unique", "context"))
    gk = [g[0] for g in good]
    claimed = {v[1] for v in res.values() if v[1] is not None}
    t.shingles()
    for i in range(len(kr.strict)):
        if res[i][0] not in ("none", "ambiguous"):
            continue
        p = bisect.bisect_right(gk, i) - 1
        lo = good[p][1] + 1 if p >= 0 else 0
        hi = good[p + 1][1] if p + 1 < len(good) else len(t.strict)
        cands = [j for j in range(lo, hi) if j not in claimed]
        if not cands or len(cands) > 6:
            continue
        a = {hash(tuple(kr.an[i][1][k:k + 3])) for k in range(max(1, len(kr.an[i][1]) - 2))}
        sc = sorted(((len(a & t.sh[j]) / max(1, len(a | t.sh[j])), j) for j in cands), reverse=True)
        if len(cands) == 1 and sc[0][0] >= 0.3 or (sc[0][0] >= 0.5 and (len(sc) == 1 or sc[0][0] - sc[1][0] >= 0.1)):
            res[i] = ("bracket", sc[0][1], round(sc[0][0], 3))
    # callees: same ordered list of callees (by their masked bytes), at least 2 calls, one target only
    byctx = collections.defaultdict(list)
    for j, c in enumerate(t.ctx):
        if len(c) >= 2:
            byctx[c].append(j)
    for i in range(len(kr.strict)):
        if res[i][0] in ("none", "ambiguous") and len(kr.ctx[i]) >= 2 and b"?" not in kr.ctx[i]:
            c = [j for j in byctx.get(kr.ctx[i], []) if j not in claimed]
            if len(c) == 1:
                res[i] = ("callees", c[0], 1.0)
    return res


_aln = {}


def align(kr, t, i, j):
    """index map KR insn -> target insn for function pair (i, j) (loose words)."""
    key = (kr.ed, t.ed, i)
    if key in _aln:
        return _aln[key]
    a, b = kr.an[i][1], t.an[j][1]
    m = {}
    if a == b:
        m = {k: k for k in range(len(a))}
    else:
        sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
        for x, y, n in sm.get_matching_blocks():
            for d in range(n):
                m[x + d] = y + d
    _aln[key] = m
    return m


def map_text(kr, t, fm, addr):
    i = kr.img.func_containing(addr)
    if i < 0:
        return ("none", None, "not in a function")
    st, j, sc = fm[i]
    if j is None:
        return (st, None, sc)
    k = (addr - kr.img.starts[i]) // 4
    m = align(kr, t, i, j)
    if k not in m:
        return ("none", None, "instruction not aligned")
    ta = t.img.starts[j] + 4 * m[k]
    # call context: when the KR address is a return address (a jal two words before), the target must have a jal there
    # whose callee is the function matched to the KR callee
    kw, tw = kr.img.text[addr // 4 - 2], t.img.text[ta // 4 - 2]
    if addr >= 8 and kw >> 26 == 3:
        kc = kr.img.fn_of.get((kw & 0x3FFFFFF) << 2)
        tc = t.img.fn_of.get((tw & 0x3FFFFFF) << 2) if tw >> 26 == 3 else None
        ok = kc is not None and tc is not None and fm[kc][1] == tc
        sc = f"{sc} call-context {'ok' if ok else 'differs'}"
    return (st, ta, sc)


def map_data(kr, t, fm, addr):
    votes = collections.Counter()
    nref = 0
    for i, a in enumerate(kr.an):
        for k, v in a[2]:
            if v != addr:
                continue
            nref += 1
            st, j, sc = fm[i]
            if j is None:
                continue
            m = align(kr, t, i, j)
            if k in m:
                for k2, v2 in t.an[j][2]:
                    if k2 == m[k]:
                        votes[v2] += 1
    if nref == 0:                                       # a table reached only through a nearby base: use the shift of those
        d = collections.Counter()
        for i, a in enumerate(kr.an):
            for k, v in a[2]:
                if addr <= v < addr + 0x100:
                    nref += 1
                    j = fm[i][1]
                    if j is not None and k in align(kr, t, i, j):
                        for k2, v2 in t.an[j][2]:
                            if k2 == align(kr, t, i, j)[k]:
                                d[v2 - v] += 1
        if nref == 0:
            return ("noref", None, "no instruction builds this address or one within 0x100 after it")
        if not d:
            return ("none", None, f"{nref} nearby refs, none mapped")
        top, n = d.most_common(1)[0]
        return ("unique(shift)" if len(d) == 1 else "conflict", (addr + top) & 0xFFFFFFFF, f"shift {top:+#x}, {n}/{nref} nearby refs")
    if not votes:
        return ("none", None, f"{nref} refs, none mapped")
    top, n = votes.most_common(1)[0]
    if len(votes) == 1 or n >= 0.9 * sum(votes.values()):
        return ("unique", top, f"{n}/{nref} refs" + ("" if len(votes) == 1 else f", {sum(votes.values()) - n} stray"))
    return ("conflict", top, f"{dict((hex(a), c) for a, c in votes.most_common(3))} of {nref}")


def map_off(kr, t, fm, off):
    used = same = diff = 0
    for i in range(len(kr.strict)):
        w = kr.img.func_words(i)
        ks = [k for k, x in enumerate(w) if (x >> 26) in sig.MEMOPS and (x & 0xFFFF) == off]
        if not ks:
            continue
        used += 1
        st, j, sc = fm[i]
        if j is None:
            continue
        m = align(kr, t, i, j)
        tw = t.img.func_words(j)
        for k in ks:
            if k in m:
                x, y = w[k], tw[m[k]]
                if (x >> 21) == (y >> 21) and (x & 0xFFFF) == (y & 0xFFFF):
                    same += 1
                    break
                elif (x >> 16) == (y >> 16):
                    diff += 1
    if used == 0:
        return ("noref", None, "no memory access with this offset in KR code")
    if same:
        return ("stable" if not diff else "stable+conflict", off, f"{same} of {used} functions keep it, {diff} aligned insns differ")
    return ("none" if not diff else "changed", None, f"0 of {used} functions keep it, {diff} aligned insns differ")


def main(eds):
    kr = Ed(KR)
    addrs = hostaddrs.collect(kr.img.text_size, 0x140000)
    # one row per (address, kind)
    uniq = {}
    for a in addrs:
        uniq.setdefault((a["addr"], a["kind"]), []).append(a["where"])
    out = {"rows": [{"addr": a, "kind": k, "where": w[:3], "n_uses": len(w)} for (a, k), w in sorted(uniq.items())], "editions": {}}
    if (OUT / "match.json").exists():                   # keep editions measured by earlier runs (e.g. the PBOOT updates, 46b)
        out["editions"] = json.loads((OUT / "match.json").read_text())["editions"]
    for ed in eds:
        t = Ed(ed)
        fm = match_funcs(kr, t)
        cnt = collections.Counter(v[0] for v in fm.values())
        print(ed, "functions KR->target:", dict(cnt), flush=True)
        rows = []
        for (a, k), w in sorted(uniq.items()):
            if k in ("wrap", "text"):
                r = map_text(kr, t, fm, a)
            elif k == "data":
                r = map_data(kr, t, fm, a)
            else:
                r = map_off(kr, t, fm, a)
            rows.append({"addr": a, "kind": k, "status": r[0], "target": r[1], "detail": str(r[2])})
        out["editions"][ed] = {"funcs": dict(cnt), "rows": rows, "n_target_funcs": len(t.img.starts)}
    (OUT / "match.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main(sys.argv[1:] or ["jp101", "us101d", "us200"])
