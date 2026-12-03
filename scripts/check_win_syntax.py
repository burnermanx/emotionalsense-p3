#!/usr/bin/env python3
"""Syntax-check the runtime and the host with the compiler of the Windows release (round 0.3.1).

The `mingw` job of ci.yml builds with the distro's gcc-mingw, whose headers still declare `usleep` and `strcasestr`; the Windows kit
(release.yml) compiles the same sources with llvm-mingw, whose headers do not, and the 0.3.0 release broke there. This runs
`clang --target=<triple>-w64-mingw32 -fsyntax-only` over every source the kit builds (runtime_sources + game_sources of the manifest:
psprecomp/src, psprecomp/src/hle, game/), with the kit's defines and flags, for x86_64 and aarch64. The generated code is not here (no game in CI).

  check_win_syntax.py [--cache DIR] [--root DIR] [--deps DIR] [--triple x86_64 --triple aarch64]

llvm-mingw is the pinned release of release.yml (LLVM_MINGW and LLVM_MINGW_UBUNTU_SHA256: the ubuntu-22.04 x86_64 build of the same release),
downloaded once into --cache and checked against that sha256. SDL2 and FFmpeg headers come from scripts/install-deps-mingw.sh
(--deps, default work/tools/mingw-deps). --root points at another source tree (a copy with a change, to see the check fail).
Exit status 0 = all compile; 1 = a source failed (the compiler's message is printed)."""
import argparse
import hashlib
import os
import re
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import make_manifest  # noqa: E402  (reads the CMake files of --root's checkout: ROOT/PSP are patched below)


def pinned(root: Path):
    yml = (HERE.parent / ".github" / "workflows" / "release.yml").read_text()
    ver = re.search(r'^\s*LLVM_MINGW:\s*"?([0-9]+)"?', yml, re.M).group(1)
    sha = re.search(r'^\s*LLVM_MINGW_UBUNTU_SHA256:\s*([0-9a-f]{64})', yml, re.M).group(1)
    return ver, sha


def fetch(cache: Path, ver: str, sha: str) -> Path:
    name = f"llvm-mingw-{ver}-ucrt-ubuntu-22.04-x86_64"
    dest = cache / name
    if (dest / "bin" / "x86_64-w64-mingw32-clang").exists():
        return dest
    cache.mkdir(parents=True, exist_ok=True)
    arc = cache / (name + ".tar.xz")
    if not arc.exists() or hashlib.sha256(arc.read_bytes()).hexdigest() != sha:
        url = f"https://github.com/mstorsjo/llvm-mingw/releases/download/{ver}/{name}.tar.xz"
        print(f"downloading {url}", flush=True)
        urllib.request.urlretrieve(url, arc)
    got = hashlib.sha256(arc.read_bytes()).hexdigest()
    if got != sha:
        sys.exit(f"llvm-mingw: sha256 {got} is not the pinned {sha}")
    with tarfile.open(arc) as t:
        t.extractall(cache, filter="data")
    return dest


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--cache", default=os.environ.get("LLVM_MINGW_CACHE", str(Path.home() / ".cache" / "es-llvm-mingw")))
    ap.add_argument("--root", default=str(HERE.parent))
    ap.add_argument("--deps", default=None)
    ap.add_argument("--triple", action="append", choices=["x86_64", "aarch64"])
    a = ap.parse_args()
    root = Path(a.root).resolve()
    deps = Path(a.deps) if a.deps else HERE.parent / "work" / "tools" / "mingw-deps"
    sdl, ff = deps / "sdl2" / "x86_64-w64-mingw32" / "include", deps / "ffmpeg" / "include"
    for d in (sdl / "SDL2", ff / "libavcodec"):
        if not d.is_dir():
            sys.exit(f"missing {d}: run scripts/install-deps-mingw.sh first")
    make_manifest.ROOT, make_manifest.PSP = root, root / "psprecomp"
    m = make_manifest.build_manifest()
    ver, sha = pinned(root)
    llvm = fetch(Path(a.cache), ver, sha)
    gen = Path(tempfile.mkdtemp(prefix="es-winsyntax-"))
    (gen / "version.h").write_text(
        '#define EMOTIONALSENSE_VERSION "%s"\n#define EMOTIONALSENSE_VERSION_FULL "%s"\n#define EMOTIONALSENSE_PSPRECOMP "%s"\n'
        % (m["version"], m["version_full"], m["psprecomp_rev"]))
    srcs = m["runtime_sources"] + m["game_sources"]
    bad = 0
    for tr in a.triple or ["x86_64", "aarch64"]:
        triple = f"{tr}-w64-mingw32"
        base = [str(llvm / "bin" / f"{triple}-clang"), "-fsyntax-only"] + [f"-D{d}" for d in m["defines"]]
        base += ["-I" + str(root / d) for d in m["include_dirs"]] + ["-I" + str(gen)]
        base += ["-isystem" + str(p) for p in (sdl / "SDL2", sdl, ff)] + m["cflags"] + m["runtime_warnings"]

        def one(s):
            r = subprocess.run(base + [str(root / s)], capture_output=True, text=True, errors="replace")
            return s, r.returncode, r.stderr

        with ThreadPoolExecutor(max_workers=os.cpu_count() or 2) as ex:
            res = list(ex.map(one, srcs))
        fails = [r for r in res if r[1]]
        for s, _, err in fails:
            print(f"FAIL {triple} {s}\n{err[-1500:]}", file=sys.stderr)
        bad += len(fails)
        print(f"{triple}: {len(res) - len(fails)} of {len(res)} sources compile with llvm-mingw {ver}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
