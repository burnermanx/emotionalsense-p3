"""The program's own update checker (round 52, "app update"; not the game's updates: those are PBOOT.PBP / `update.*`).

check(): asks GitHub for the latest final release (never a -rc), at most once a day, and returns what the launcher
shows: version, notes for players, the package of this platform and its sha256 (from the release's SHA256SUMS).
apply: download, check the sha256, then swap the program files (AppImage: a new file beside the old one; zip / tar.gz:
file by file, the old ones renamed to *.old and undone on any failure). `EmotionalSense-P3-data/` is never touched.
Nothing here runs without the player's click, and network errors are only logged.
"""
from __future__ import annotations

import json
import os
import platform
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import time
import urllib.request
import zipfile
from pathlib import Path
from typing import Callable, Optional

API = "https://api.github.com/repos/burnermanx/emotionalsense-p3/releases/latest"
API_ENV = "EMOTIONALSENSE_APP_UPDATE_URL"      # tests only: a local fake of the "latest release" JSON
CHECK_ENV = "EMOTIONALSENSE_APP_UPDATE_CHECK"  # on | off, wins over launcher.json
DAY = 24 * 3600
MARKER = ".app_update_from"                    # in the program folder: the *.old files (or the old AppImage) to delete at the next start
PRODUCT = "EmotionalSense-P3"
_VER = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)$")


def parse_version(s: str) -> Optional[tuple]:
    """(major, minor, patch) of '0.4.0' / 'v0.4.0'; None for anything else, a -rc included."""
    m = _VER.match(str(s).strip())
    return tuple(int(x) for x in m.groups()) if m else None


def is_newer(candidate: str, current: str) -> bool:
    a, b = parse_version(candidate), parse_version(current)
    return bool(a and b and a > b)


def parse_sums(text: str) -> dict:
    """SHA256SUMS ('<hex>  <name>' or '<hex> *<name>') -> {name: hex}."""
    out = {}
    for ln in text.splitlines():
        m = re.match(r"^([0-9a-fA-F]{64}) [ *](.+)$", ln.strip("\r\n"))
        if m:
            out[m.group(2).strip()] = m.group(1).lower()
    return out


def player_notes(body: str) -> str:
    """The release page's top: the lines for players, without the heading and the footer links."""
    keep = []
    for ln in (body or "").replace("\r", "").splitlines():
        if ln.startswith(("As always", "**Which file", "**The full")):
            break
        if ln.startswith("#"):
            continue
        keep.append(ln)
    return "\n".join(keep).strip()


def package_suffix() -> Optional[str]:
    """The tail of this install's package name, or None (a source checkout: nothing to install)."""
    m = platform.machine().lower()
    if os.environ.get("APPIMAGE"):
        return "linux-%s.AppImage" % ("aarch64" if m in ("aarch64", "arm64") else "x86_64")
    if not getattr(sys, "frozen", False):
        return None
    if sys.platform.startswith("win"):
        return "windows-%s.zip" % ("arm64" if m in ("arm64", "aarch64") else "x86_64")
    if sys.platform.startswith("linux"):
        return "linux-%s.tar.gz" % ("aarch64" if m in ("aarch64", "arm64") else "x86_64")
    return None


def can_apply() -> bool:
    """The RecompLauncher installs for itself: only the notice there."""
    return package_suffix() is not None and not os.environ.get("RECOMPLAUNCHER_MODE")


def enabled(cfg: dict) -> bool:
    v = os.environ.get(CHECK_ENV) or str(cfg.get("app_update_check", "on"))
    return v.strip().lower() != "off"


def _get(url: str, timeout: float) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "EmotionalSense-P3-launcher", "Accept": "application/vnd.github+json"})
    kw = {}
    if url.startswith("https"):
        import es_texpack
        kw["context"] = es_texpack.ssl_context()
    with urllib.request.urlopen(req, timeout=timeout, **kw) as r:
        return r.read(8 << 20)


def fetch_latest(current: str, suffix: Optional[str], timeout: float = 5.0) -> Optional[dict]:
    """The newer final release for this platform, or None (up to date, a draft/rc, no package for us, no checksum, or any error)."""
    rel = json.loads(_get(os.environ.get(API_ENV) or API, timeout))
    if rel.get("draft") or rel.get("prerelease"):
        return None
    ver = str(rel.get("tag_name", "")).lstrip("v")
    if not is_newer(ver, current):
        return None
    assets = {a["name"]: a["browser_download_url"] for a in rel.get("assets", []) if "name" in a and "browser_download_url" in a}
    notes = player_notes(rel.get("body", ""))
    if not suffix:                                  # a source checkout: the notice only
        return {"version": ver, "notes": notes, "url": "", "name": "", "sha256": ""}
    name = f"{PRODUCT}-{ver}-{suffix}"
    if name not in assets or "SHA256SUMS" not in assets:
        return None
    sha = parse_sums(_get(assets["SHA256SUMS"], timeout).decode("utf-8", "replace")).get(name)
    return {"version": ver, "notes": notes, "url": assets[name], "name": name, "sha256": sha} if sha else None


def check(cfg: dict, current: str, now: Optional[float] = None, force: bool = False, log: Callable[[str], None] = lambda s: None) -> Optional[dict]:
    """Updates cfg in place (app_update_last, app_update_info: the caller saves it) and returns the update to offer, or None.
    Off, or asked less than a day ago: only the cached answer. An error is logged and keeps the cached answer."""
    now = time.time() if now is None else now
    if not force and not enabled(cfg):
        return None
    last = float(cfg.get("app_update_last") or 0)
    if force or not last or now - last >= DAY:
        cfg["app_update_last"] = now
        try:
            cfg["app_update_info"] = fetch_latest(current, package_suffix())
        except Exception as e:                      # noqa: BLE001  silent by design: never a dialog
            log(f"app update check failed: {e}")
    return pending(cfg, current, include_skipped=True)


def pending(cfg: dict, current: str, include_skipped: bool = False) -> Optional[dict]:
    """The cached update when it is still newer than this program and (unless asked) not the one the player skipped."""
    info = cfg.get("app_update_info")
    if not isinstance(info, dict) or not is_newer(str(info.get("version", "")), current):
        return None
    if not include_skipped and cfg.get("app_update_skipped") == info["version"]:
        return None
    return info


def opens_launcher(cfg: dict, current: str) -> bool:
    """startup_action's input: a known, not skipped update that the launcher has not announced yet (once per version)."""
    info = pending(cfg, current)
    return bool(info and cfg.get("app_update_shown") != info["version"])


# -- applying ----------------------------------------------------------------

class UpdateError(RuntimeError):
    pass


def download_package(info: dict, dest_dir: Path, progress: Callable[[float], None], cancelled: Callable[[], bool]) -> Path:
    """The package in dest_dir, its sha256 checked (es_texpack.download refuses a mismatch and removes the part)."""
    import es_texpack
    dest = dest_dir / info["name"]
    try:
        es_texpack.download(info["url"], info["sha256"], dest, progress, cancelled)
    except es_texpack.Cancelled:
        raise
    except es_texpack.TexPackError as e:
        raise UpdateError(str(e))
    return dest


def install_appimage(pkg: Path, current: Path) -> Path:
    """The new AppImage beside the old one (the old is deleted by the new one at its first start). Returns the new path."""
    new = current.with_name(pkg.name)
    if new == current:
        raise UpdateError("same file")
    os.replace(pkg, new) if pkg.parent == new.parent else shutil.move(str(pkg), str(new))
    new.chmod(new.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    (current.parent / MARKER).write_text(current.name + "\n")
    return new


def _extract(pkg: Path, tmp: Path) -> Path:
    """Unpack into tmp (members outside it refused) and return the program folder inside."""
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    root = tmp.resolve()
    if pkg.name.endswith(".zip"):
        with zipfile.ZipFile(pkg) as z:
            for m in z.infolist():
                t = (tmp / m.filename).resolve()
                if t != root and root not in t.parents:
                    raise UpdateError(f"unsafe path {m.filename}")
            z.extractall(tmp)
    else:
        with tarfile.open(pkg) as tf:
            for m in tf.getmembers():
                t = (tmp / m.name).resolve()
                if t != root and root not in t.parents:
                    raise UpdateError(f"unsafe path {m.name}")
            tf.extractall(tmp, **({"filter": "data"} if hasattr(tarfile, "data_filter") else {}))
    top = [p for p in tmp.iterdir()]
    if len(top) != 1 or not top[0].is_dir():
        raise UpdateError("unexpected package layout")
    return top[0]


_move = shutil.move       # the tests make it fail half way


def install_tree(pkg: Path, appdir: Path, data_name: str = "EmotionalSense-P3-data") -> None:
    """Swap the program files file by file: an existing file is renamed to <name>.old (allowed for a running .exe / loaded DLL),
    the new one moves in. Any failure undoes every step. Only files of the package are touched, never `data_name`.
    The *.old list goes to MARKER for the next start."""
    tmp = appdir.with_name(appdir.name + ".update")
    done: list = []          # (new_path, old_path or None)
    try:
        src = _extract(pkg, tmp)
        files = [p for p in sorted(src.rglob("*")) if (p.is_file() or p.is_symlink())
                 and p.relative_to(src).parts[0] != data_name]
        for p in files:
            rel = p.relative_to(src)
            dst = appdir / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            old = None
            if dst.exists() or dst.is_symlink():
                old = dst.with_name(dst.name + ".old")
                if old.exists() or old.is_symlink():
                    old.unlink()
                os.rename(dst, old)
            done.append((dst, old))
            _move(str(p), str(dst))
    except BaseException as e:
        for dst, old in reversed(done):
            try:
                if dst.exists() or dst.is_symlink():
                    dst.unlink()
                if old is not None:
                    os.rename(old, dst)
            except OSError:
                pass
        shutil.rmtree(tmp, ignore_errors=True)
        if isinstance(e, UpdateError):
            raise
        raise UpdateError(str(e))
    shutil.rmtree(tmp, ignore_errors=True)
    (appdir / MARKER).write_text("".join(str(o.relative_to(appdir)) + "\n" for _, o in done if o is not None))


def cleanup_old(appdir: Path, own: Optional[str] = None) -> int:
    """At the start after an update: delete what MARKER lists (the *.old files, or the old AppImage unless it is this very file)."""
    mk = appdir / MARKER
    n = 0
    try:
        names = mk.read_text().splitlines()
    except OSError:
        return 0
    for rel in names:
        p = (appdir / rel)
        if not rel or ".." in Path(rel).parts or p.name == own or not (p.name.endswith(".old") or p.name.endswith(".AppImage")):
            continue
        try:
            p.unlink()
            n += 1
        except OSError:
            pass
    mk.unlink(missing_ok=True)
    return n


def apply(info: dict, appdir: Path, appimage: Optional[str], progress: Callable[[float], None] = lambda f: None,
          cancelled: Callable[[], bool] = lambda: False) -> list:
    """The whole update after the player's click: download, sha256, swap. Returns the command that starts the new program.
    Whatever fails (or is cancelled) leaves the installed program as it was; the download folder is always removed."""
    tmp = (Path(appimage).parent / ".es-update") if appimage else appdir.with_name(appdir.name + ".download")
    try:
        pkg = download_package(info, tmp, progress, cancelled)
        if appimage:
            return [str(install_appimage(pkg, Path(appimage)))]
        install_tree(pkg, appdir)
        return [str(appdir / Path(sys.executable).name)]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def restart(cmd: list) -> None:
    """Start the new program (the system's environment, not this bundle's) and let the caller quit."""
    import es_env
    subprocess.Popen(cmd, env=es_env.child_env(), cwd=str(Path(cmd[0]).parent), start_new_session=not sys.platform.startswith("win"))
