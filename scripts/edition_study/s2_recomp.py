#!/usr/bin/env python3
"""Step 2: allegrexrecomp `funcs` + `emit` on each decrypted+relocated executable (psprecomp unchanged), into
~/es-v0/<edition>/{work,gen}. Records exit codes, function counts and the tool's own summary lines."""
import json, subprocess, sys, shutil, time
from common import *


def run(ed):
    d = OUT / ed
    if not (d / "eboot.elf").exists():
        print(ed, "no decrypted executable"); return None
    w = d / "work"; w.mkdir(exist_ok=True)
    res = {"edition": ed}
    t = time.time()
    r = subprocess.run([str(RECOMP), "funcs", str(d / "eboot.elf")], cwd=w, capture_output=True, text=True)
    res["funcs_rc"] = r.returncode; res["funcs_tail"] = r.stdout.splitlines()[-6:] + r.stderr.splitlines()[-3:]
    g = d / "gen"
    if g.exists(): shutil.rmtree(g)
    g.mkdir()
    r = subprocess.run([str(RECOMP), "emit", str(d / "eboot.elf"), str(g), "djmax"], cwd=w, capture_output=True, text=True)
    res["emit_rc"] = r.returncode; res["emit_tail"] = r.stdout.splitlines()[-6:] + r.stderr.splitlines()[-5:]
    res["gen_files"] = len(list(g.glob("*.c")))
    # syntax-only compile of every generated file (the kit's compiler is not needed to know whether it is valid C)
    from concurrent.futures import ThreadPoolExecutor
    inc = ["-I", str(REPO / "psprecomp/include"), "-I", str(g)]
    def chk(f):
        return subprocess.run(["clang", "-fsyntax-only", "-w", *inc, str(f)], capture_output=True, text=True).returncode
    with ThreadPoolExecutor(16) as ex:
        rcs = list(ex.map(chk, sorted(g.glob("*.c"))))
    res["syntax_ok"] = rcs.count(0); res["syntax_fail"] = len(rcs) - rcs.count(0)
    res["funcs_summary"] = [l.strip() for l in subprocess.run([str(RECOMP), "funcs", str(d / "eboot.elf")], cwd=w, capture_output=True, text=True).stdout.splitlines()[1:7] if l.strip()]
    res["secs"] = round(time.time() - t, 1)
    (d / "recomp.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res))
    return res


if __name__ == "__main__":
    for ed in (sys.argv[1:] or EDITIONS):
        run(ed)
