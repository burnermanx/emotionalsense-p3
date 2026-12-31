#!/usr/bin/env python3
"""EmotionalSense launcher: window by default, command line for scripts and CI.

    EmotionalSense-P3                         window (Tk)
    EmotionalSense-P3 --iso game.iso --prepare    prepare, no window
    EmotionalSense-P3 --run [-- game args]    run the prepared game
    EmotionalSense-P3 --selftest              build and run the runtime test
    options: --data DIR  --kit DIR  --lang auto|en|pt-BR|es|ja|ko  --jobs N
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from typing import Optional
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import es_edition  # noqa: E402
import es_i18n  # noqa: E402
import es_keymap  # noqa: E402
from es_i18n import t  # noqa: E402

CONFIG_DEFAULTS = {
    "language": "auto",
    "scale": "auto",          # internal resolution: auto, native (the output's size), 1 to 8
    "present_filter": "sharp",  # final picture filter: sharp, nearest, linear
    "tex_upscale": "off",     # real-time upscale of textures the pack has no file for: off, lanczos
    "aa": "off",              # anti-aliasing: off, ssaa2, ssaa4
    "high_fps": "auto",       # frames between the guest's 59.94 Hz ones, at the screen rate: auto (on for a fixed refresh screen), off, on
    "high_fps_effects": "on", # with high_fps: the HUD effects (judgment, combo) drawn between two frames, one frame late: on, off
    "audio_offset": 0,        # ms, -200..500: positive delays notes and judgment against the music (docs/av-offset.md)
    "video_offset": 0,        # ms, -200..200: positive draws the notes earlier
    "keysounds": "buttons",   # buttons (the original), or music: every keysound plays on time by itself (docs/av-offset.md)
    "audio_output": "stereo",  # stereo, or mono: (L+R)/2 on both channels, for devices with one speaker
    "audio_buf": "auto",      # audio buffer: auto (the game's choice), low, normal, high or ms (docs/audio.md)
    "high_fps_migrated": True,  # absent before 0.6.0: an "off" of high_fps goes back to the default once
    "vrr": "auto",            # variable refresh rate (FreeSync, G-Sync): auto (detected where the system says), on, off
    "unlock": True,
    "unlock_items": True,
    "key_trim": "default",    # default or frames
    "texture_pack": "",       # a folder chosen by hand (launcher.json only); wins over "texpack"
    "texpack": "off",         # AI high-resolution textures built by the launcher (es_texpack): off or on
    "texpack_auto": "on",     # with the pack on: upscale the textures the game finds new, in the background while it runs (es_texpack.AutoUpscaler)
    "texpack_model": "avideo4",  # the pack's model: avideo4 (any Vulkan GPU, default) or dat2 (maximum: ONNX Runtime, CUDA/DirectML)
    "renderer": "auto",       # auto, vulkan, software
    "confirm": "auto",        # auto (by language), circle, cross
    "refresh": "native",      # full screen: native (borderless, desktop rate), auto (60, else 120 exclusive), 60, 120
    "fever": "respect",       # Fever mode: respect (automatic, lane speed kept) or original (PSP)
    "score": "respect",       # scoring display: respect (0..1,000,000 from the judgment %) or original (PSP)
    "speed": "respect",       # speed system: respect (Auto Velocity, steps of 0.1, 1.0x-7.0x) or original (PSP, 0.5x-7.0x)
    "button_style": "auto",   # button symbols: auto (follows the controller), playstation, xbox, steamdeck, switch, keyboard
    "triggers_2t": "stick",   # LT/RT in 3.2T, 4.2T and 6.2T songs: stick (the side notes) or lr (L/R, the speed)
    "keymap": "",             # keyboard keys that differ from the default, "cross=z,circle=x" (es_keymap; "" = the default)
    "padmap": "",             # the same for the controller ("cross=B,..."); the game reads both from launcher.json
    "start_mode": "last",     # start in: last (remembered by the game), window, fullscreen (borderless)
    "video_upscale": "on",    # the background video upscaled (FSR 1.0 + sharpening) at internal scale 2 and up: on, off
    "bga_smooth": "0",        # background video: 0 (as the game draws it) or blend
    "edition": "auto",        # the edition played last (kr100, kr102, jp, us100, us101, us200); auto = KR 1.00 (round 51)
    "app_update_check": "on", # look for a new version of this program (at most once a day): on or off (es_appupdate)
    "app_update_last": 0,     # the last check (epoch seconds), the answer it got and what the player did with it
    "app_update_info": None,
    "app_update_skipped": "",
    "app_update_shown": "",
    "update_notice": False,   # the one-time note that the 1.02 mix (<data>/update/) is gone and became the kr102 edition
    "calib_prompted": False,  # the calibration was offered after a preparation (once; state, not an option)
}

REFRESH_VALUES = ("native", "auto", "60", "120")
FEVER_VALUES = ("respect", "original")
SCORE_VALUES = ("respect", "original")
SPEED_VALUES = ("respect", "original")
BUTTON_STYLE_VALUES = ("auto", "playstation", "xbox", "steamdeck", "switch", "keyboard")
TRIGGERS_2T_VALUES = ("stick", "lr")
APP_UPDATE_VALUES = ("on", "off")
START_MODE_VALUES = ("last", "window", "fullscreen")
BGA_VALUES = ("0", "blend")
PRESENT_FILTER_VALUES = ("sharp", "nearest", "linear")
AA_VALUES = ("off", "ssaa2", "ssaa4")
TEX_UPSCALE_VALUES = ("off", "lanczos")
TEXPACK_MODEL_VALUES = ("avideo4", "dat2")
HIGH_FPS_VALUES = ("off", "on")
AUDIO_OUTPUT_VALUES = ("stereo", "mono")
KEYSOUNDS_VALUES = ("buttons", "music")
AUDIO_BUF_VALUES = ("auto", "low", "normal", "high", "16", "24", "32", "40", "60")
OFFSET_RANGES = {"audio_offset": (-200, 500), "video_offset": (-200, 200)}


def offset_value(key: str, v) -> int:
    """A whole number of ms within the key's range, else 0 (game/av_offset.c does the same)."""
    lo, hi = OFFSET_RANGES[key]
    try:
        n = int(str(v).strip())
    except ValueError:
        return 0
    return n if lo <= n <= hi else 0


HIGH_FPS_MODES = ("auto", "off", "on")
VRR_VALUES = ("auto", "on", "off")

CONFIRM_VALUES = ("auto", "circle", "cross")
CIRCLE_LANGS = ("ja", "ko")   # Asian languages confirm with circle; every other language with cross


def resolve_confirm(value: str, lang: str) -> str:
    """'auto' follows the launcher language: ja and ko -> circle, anything else
    (pt-BR, en, es and any language added later) -> cross."""
    if value in ("circle", "cross"):
        return value
    return "circle" if lang in CIRCLE_LANGS else "cross"


def load_config(data: Path) -> dict:
    cfg = dict(CONFIG_DEFAULTS)
    try:
        stored = json.loads((data / "launcher.json").read_text())
        if "high_fps_migrated" not in stored:       # 0.6.0: once, so that updating shows the smoother notes
            stored.update({"high_fps": "auto"} if stored.get("high_fps") == "off" else {})
            stored["high_fps_migrated"] = True
            try:                                    # written back: the game's own dialog reads this file
                (data / "launcher.json").write_text(json.dumps(stored, indent=1))
            except OSError:
                pass
        cfg.update({k: v for k, v in stored.items() if k in CONFIG_DEFAULTS})
        cfg["keymap"], cfg["padmap"] = es_keymap.from_file(stored)
    except (OSError, ValueError, AttributeError):
        pass
    return cfg


GAME_EXIT_OPEN_LAUNCHER = 75    # the game's exit code for "Abrir o launcher" in its options dialog (game/exit_dialog.c, docs/options-dialog.md)
GAME_EXIT_RESTART = 76          # "Reiniciar o jogo" in the same dialog: the launcher that waited opens the same game again


def edition_prepared(data: Path, key: str, kit: Path) -> bool:
    """The edition is supported and its game is built in <data>/editions/<key> (kr100: the data folder itself)."""
    import es_prepare
    if key not in es_edition.EDITIONS or not es_edition.EDITIONS[key].supported:
        return False
    try:
        return es_prepare.Preparer(es_prepare.PrepareOptions(
            iso=Path("."), data_dir=es_edition.edition_dir(data, key), kit_dir=kit, edition=key, root=data)).is_prepared()
    except Exception:                                       # noqa: BLE001  a damaged folder must not stop the app
        return False


def rebuildable_editions(data: Path, kit: Path, cfg: Optional[dict] = None) -> list:
    """Round 58: the editions that are not prepared (a new kit or program version changes the stamp of every one) but whose
    disc is still extracted here (an update: its base's, and the PBOOT.PBP it installed), so they only need the steps after
    the extraction and no image. The edition played last (launcher.json `edition`) comes first, then the table's order."""
    import es_prepare
    out = []
    for k, e in es_edition.EDITIONS.items():
        if not e.supported or edition_prepared(data, k, kit):
            continue
        d = es_edition.edition_dir(data, k)
        if e.base:
            ok = es_prepare.base_ready(data, e) and (es_prepare.installed_update(d, e.disc_id) / "PBOOT.PBP").is_file()
        else:
            ok = es_prepare.data_ready(d, k)
        if ok:
            out.append(k)
    last = str((cfg or {}).get("edition", "auto"))
    return sorted(out, key=lambda k: k != last)


PREPARED_MARKER = "es_prepared.json"


def mark_prepared(data: Path, key: str, done: bool = True) -> None:
    """`<data>/es_prepared.json` lists the editions the CLI has prepared: the `done` file of recomplauncher.json. `prepared.json` is
    KR 1.00's alone (the other editions keep theirs in editions/<key>), so RecompLauncher could not see another disc as prepared.
    It is taken out when a preparation of the edition starts and put back when it ends; no editions left, no file."""
    f = Path(data) / PREPARED_MARKER
    try:
        have = [k for k in json.loads(f.read_text()).get("editions", []) if k in es_edition.EDITIONS]
    except (OSError, ValueError, AttributeError):
        have = []
    have = sorted((set(have) | {key}) if done else (set(have) - {key}))
    if have:
        Path(data).mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps({"editions": have}))
    else:
        f.unlink(missing_ok=True)


def prepared_editions(data: Path, kit: Path) -> list:
    """The editions the player can pick (round 51b), in the table's order."""
    return [k for k in es_edition.EDITIONS if edition_prepared(data, k, kit)]


def preparable_updates(data: Path, kit: Path) -> list:
    """The update editions whose base edition is prepared (so a PBOOT.PBP can be prepared for them)."""
    return [k for k, e in es_edition.EDITIONS.items() if e.base and e.supported and edition_prepared(data, e.base, kit)]


def last_edition(data: Path, cfg: dict, kit: Path) -> str:
    """The edition the app opens: the one played last (launcher.json `edition`) when it is still prepared, else KR 1.00
    (what `auto` meant before the editions)."""
    key = str(cfg.get("edition", "auto"))
    if key != es_edition.DEFAULT and edition_prepared(data, key, kit):
        return key
    if not edition_prepared(data, es_edition.DEFAULT, kit):      # a folder with only another edition (a JP-only player)
        return next(iter(prepared_editions(data, kit)), next(iter(rebuildable_editions(data, kit, cfg)), es_edition.DEFAULT))
    return es_edition.DEFAULT


def remember_edition(data: Path, cfg: dict, key: str) -> None:
    """Record `key` as the edition played last, keeping what the game's options dialog wrote since the last read."""
    reload_config(data, cfg)
    if cfg.get("edition") != key:
        cfg["edition"] = key
        save_config(data, cfg)


def update_notice(data: Path, cfg: dict) -> Optional[str]:
    """The one-time text for a player who had the old 1.02 mix (<data>/update/DATA.TPA): the update is now the kr102
    edition, prepared from its PBOOT.PBP. None when there is nothing to say or it was said. The folder is never deleted."""
    import es_prepare
    if cfg.get("update_notice") or es_prepare.old_update_dir(data) is None:
        return None
    cfg["update_notice"] = True
    save_config(data, cfg)
    return t("update.moved", path=str(data / "update"))


def startup_action(ready: bool, back_to_launcher: bool = False, app_update: bool = False) -> str:
    """What opening the app does: "game" when the game is ready to run (prepared, nothing to rebuild, no error, no new
    version of the program to announce), else "launcher"."""
    return "game" if ready and not back_to_launcher and not app_update else "launcher"


def after_game(code: int, auto_started: bool) -> str:
    """What happens when the game ends: "quit" (a normal exit of a game the app opened by itself), "launcher" (the dialog's
    "Open the launcher", or a game the player started from the launcher) or "restart" (the dialog's "Restart the game": run the game again, window hidden) or "launcher_error" (any other code: the launcher
    shows the error / the crash report as before, never hidden and never closed on its own)."""
    if code == GAME_EXIT_OPEN_LAUNCHER:
        return "launcher"
    if code == GAME_EXIT_RESTART:
        return "restart"
    if code != 0:
        return "launcher_error"
    return "quit" if auto_started else "launcher"


def _program_version(kit: Path) -> str:
    """The version number of this program, plain (0.4.0): the kit's manifest, else the launcher's own."""
    import es_version
    try:
        v = json.loads((kit / "manifest.json").read_text())["version_full"]
    except (OSError, ValueError, KeyError):
        v = es_version.VERSION
    return str(v).split("-")[0].split("+")[0]


def reload_config(data: Path, cfg: dict) -> None:
    """Takes launcher.json again into `cfg`, in place: the game's own options dialog (SELECT on the title) writes it while
    the launcher waits, and a save_config of the stale copy would erase the change."""
    cfg.update(load_config(data))


def save_config(data: Path, cfg: dict) -> None:
    data.mkdir(parents=True, exist_ok=True)
    out = dict(cfg)
    out.update(es_keymap.to_file(str(cfg.get("keymap", "") or ""), str(cfg.get("padmap", "") or "")))
    (data / "launcher.json").write_text(json.dumps(out, indent=1))


# The sync-collection mode (`--sync-log`, or EMOTIONALSENSE_SYNC_LOG=1 in the environment, which is the
# way to turn it on from Steam's launch options): the game's diagnostic log with the clock, vblank and audio
# traces, written to <data>/logs/sync-<time>.log. Only cheap traces: the per-frame picture hash of
# TRACE_FPS would load a small CPU like the Deck's and disturb what is being measured.
SYNC_ENV = {"EMOTIONALSENSE_LOG": "1", "EMOTIONALSENSE_TRACE_CLOCK": "1", "EMOTIONALSENSE_TRACE_AUDIO": "1"}


def sync_log_wanted(flag: bool = False) -> bool:
    v = os.environ.get("EMOTIONALSENSE_SYNC_LOG", "")
    return bool(flag or (v and v != "0"))


def sync_header(data: Path, cmd, env: dict) -> str:
    """What a reader needs to interpret the log, with no personal data (paths are scrubbed later)."""
    import platform
    keys = ("SteamDeck", "SteamOS", "SteamGameId", "XDG_SESSION_TYPE", "XDG_CURRENT_DESKTOP", "WAYLAND_DISPLAY",
            "DISPLAY", "ENABLE_GAMESCOPE_WSI", "GAMESCOPE_WAYLAND_DISPLAY", "SDL_AUDIODRIVER", "SDL_VIDEODRIVER",
            "PULSE_LATENCY_MSEC", "PIPEWIRE_LATENCY", "APPIMAGE", "LD_PRELOAD", "DXVK_FRAME_RATE")
    cpu = ""
    try:
        for ln in Path("/proc/cpuinfo").read_text().splitlines():
            if ln.startswith("model name"):
                cpu = ln.split(":", 1)[1].strip()
                break
    except OSError:
        cpu = platform.processor()
    try:
        ver = json.loads((Path(cmd[0]).parent.parent / "manifest.json").read_text()).get("version_full", "?")
    except (OSError, ValueError, IndexError):
        ver = "?"
    lines = ["# EmotionalSense-P3 sync log", f"# time: {time.strftime('%Y-%m-%d %H:%M:%S')}",
             f"# platform: {platform.platform()} cpu: {cpu} cores: {os.cpu_count()}",
             f"# argv: {' '.join(str(c) for c in cmd[1:])}"]
    lines += [f"# env {k}={env[k]}" for k in keys if k in env]
    return "\n".join(lines) + "\n"


def spawn_game(cmd, env: dict, data: Path, sync_log: bool = False, cfg: Optional[dict] = None):
    """Start the game. With the sync log the game's output goes to <data>/logs/sync-<time>.log
    (never to the terminal); finish_game() scrubs the user's name out of it afterwards. With `cfg`, the AI pack
    grows while the game runs (es_texpack.start_auto: new textures upscaled in the background); finish_game() stops it."""
    if cfg is not None:
        import es_texpack
        for n in (es_texpack.SCENE_FILE, es_texpack.STATUS_FILE):      # what a game that died left behind
            (es_texpack.queue_dir(data) / n).unlink(missing_ok=True)
    p = _spawn(cmd, env, data, sync_log)
    if cfg is not None:
        p.auto = es_texpack.start_auto(data, Path(cmd[0]), cfg, log=lambda s: print(s, file=sys.stderr))   # type: ignore[attr-defined]
    return p


def _spawn(cmd, env: dict, data: Path, sync_log: bool):
    if not sync_log_wanted(sync_log):
        return subprocess.Popen(cmd, env=env)
    env = dict(env)
    env.update(SYNC_ENV)
    logs = data / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    path = logs / time.strftime("sync-%Y%m%d-%H%M%S.log")
    f = open(path, "w", encoding="utf-8")
    f.write(sync_header(data, cmd, env))
    f.flush()
    p = subprocess.Popen(cmd, env=env, stdout=f, stderr=subprocess.STDOUT)
    f.close()
    p.sync_log = path                                   # type: ignore[attr-defined]
    return p


def finish_game(p, wait: bool = True) -> None:
    """After the game ended: stop the background upscaler (the batch in hand finishes first, `wait`) and scrub the sync log."""
    auto = getattr(p, "auto", None)
    if auto is not None:
        auto.stop(300.0 if wait else 0.0)
    path = getattr(p, "sync_log", None)
    if path:
        try:
            path.write_text(scrub_paths(path.read_text(encoding="utf-8", errors="replace")), encoding="utf-8")
            print(f"sync log: {path}", file=sys.stderr)
        except OSError:
            pass


def game_command(exe: Path, data: Path, cfg: dict, extra=(), confirm: str = "", verbose: bool = False,
                 edition: str = "kr100") -> tuple:
    """(argv, env) for the prepared game, from the launcher options. `confirm`
    overrides the option (circle, cross or auto). `verbose` turns the game's diagnostic log on
    (it prints nothing by default)."""
    import es_env
    env = es_env.game_env()
    env["EMOTIONALSENSE_DATA"] = str(data)
    if verbose:
        env["EMOTIONALSENSE_LOG"] = "1"
    # The system's own environment first (never the launcher's `_internal`, see es_env), then
    # what the game ships with: its folder (SDL2/FFmpeg of the kit).
    env["LD_LIBRARY_PATH"] = os.pathsep.join(d for d in (str(exe.parent), env.get("LD_LIBRARY_PATH", "")) if d)
    argv = [str(exe), "--data", str(data)]
    if edition != "kr100":          # the game resolves <data>/editions/<edition> itself
        argv += ["--edition", edition]
    if cfg.get("scale", "auto") != "auto":
        argv += ["--internal-scale", str(cfg["scale"])]
    pf, aa = str(cfg.get("present_filter", "sharp")), str(cfg.get("aa", "off"))
    argv += ["--present-filter", pf if pf in PRESENT_FILTER_VALUES else "sharp", "--aa", aa if aa in AA_VALUES else "off"]
    tu = str(cfg.get("tex_upscale", "off"))
    argv += ["--tex-upscale", tu if tu in TEX_UPSCALE_VALUES else "off"]
    hf = str(cfg.get("high_fps", "auto"))
    argv += ["--high-fps", hf if hf in HIGH_FPS_MODES else "auto"]
    hfe = str(cfg.get("high_fps_effects", "on"))
    argv += ["--high-fps-effects", hfe if hfe in HIGH_FPS_VALUES else "on"]
    vrr = str(cfg.get("vrr", "auto"))
    argv += ["--vrr", vrr if vrr in VRR_VALUES else "auto"]
    for key in OFFSET_RANGES:
        n = offset_value(key, cfg.get(key, 0))
        if n:                        # 0 is the game's default: an EMOTIONALSENSE_*_OFFSET variable still applies
            argv += ["--" + key.replace("_", "-"), str(n)]
    if str(cfg.get("keysounds", "buttons")) == "music":
        argv += ["--keysounds", "music"]
    if str(cfg.get("audio_output", "stereo")) == "mono":
        argv += ["--audio-output", "mono"]
    buf = str(cfg.get("audio_buf", "auto"))
    if buf != "auto" and buf in AUDIO_BUF_VALUES:
        argv += ["--audio-buf", buf]
    if cfg.get("renderer", "auto") != "auto":
        argv += ["--renderer", cfg["renderer"]]
    mode = resolve_confirm(confirm or cfg.get("confirm", "auto"), es_i18n.language())
    argv += ["--confirm", mode]
    env["EMOTIONALSENSE_CONFIRM"] = mode
    # No rate chosen ("native"): the game's full screen is a borderless window.
    if cfg.get("refresh", "native") != "native":
        env["EMOTIONALSENSE_REFRESH"] = str(cfg["refresh"])
    fever = cfg.get("fever", "respect")
    env["EMOTIONALSENSE_FEVER"] = fever if fever in FEVER_VALUES else "respect"
    score = cfg.get("score", "respect")
    env["EMOTIONALSENSE_SCORE"] = score if score in SCORE_VALUES else "respect"
    speed = cfg.get("speed", "respect")
    env["EMOTIONALSENSE_SPEED"] = speed if speed in SPEED_VALUES else "respect"
    style = cfg.get("button_style", "auto")
    env["EMOTIONALSENSE_BUTTONS"] = style if style in BUTTON_STYLE_VALUES else "auto"
    trig = cfg.get("triggers_2t", "stick")
    env["EMOTIONALSENSE_TRIGGERS_2T"] = trig if trig in TRIGGERS_2T_VALUES else "stick"
    keymap = es_keymap.normalize(str(cfg.get("keymap", "") or ""))
    if keymap:
        env["EMOTIONALSENSE_KEYMAP"] = keymap
        argv += ["--keymap", keymap]
    start_mode = str(cfg.get("start_mode", "last"))
    env["EMOTIONALSENSE_FULLSCREEN"] = {"window": "0", "fullscreen": "1"}.get(start_mode, "auto")
    # RecompLauncher's Big Picture mode: "Last" opens in full screen (a named window/fullscreen option still wins).
    if start_mode not in ("window", "fullscreen") and env.get("RECOMPLAUNCHER_MODE") == "bigpicture":
        env["EMOTIONALSENSE_FULLSCREEN"] = "1"
    # The game's own prompts (exit confirmation) follow the launcher language.
    env["EMOTIONALSENSE_LANG"] = es_i18n.language()
    env["EMOTIONALSENSE_VIDEO_FSR"] = "0" if str(cfg.get("video_upscale", "on")) == "off" else "1"
    env["EMOTIONALSENSE_BGA_SMOOTH"] = "blend" if str(cfg.get("bga_smooth", "0")) == "blend" else "0"
    env["EMOTIONALSENSE_UNLOCK"] = "1" if cfg.get("unlock", True) else "0"
    env["EMOTIONALSENSE_UNLOCK_ITEMS"] = "1" if cfg.get("unlock_items", True) else "0"
    if cfg.get("key_trim", "default") != "default":
        env["EMOTIONALSENSE_KEY_TRIM"] = str(cfg["key_trim"])
    import es_texpack
    env.update(es_texpack.pack_env(data, cfg))
    return argv + list(extra), env


ISSUES_URL = "https://github.com/burnermanx/emotionalsense-p3/issues/new"


def crash_reports(data: Path) -> list:
    """The crash/hang reports the game wrote, oldest first."""
    return sorted((data / "crashes").glob("crash-*.txt"))


_USER_DIR = re.compile(r"(?i)((?:^|[\\/])(?:home|users)[\\/])[^\\/]+")


def scrub_paths(text: str) -> str:
    """Hide the user name in paths (/home/<n>, /Users/<n>, C:\\Users\\<n>, Z:/home/<n>) and the
    home folder itself, so nothing personal reaches a public issue. Same rule as the game's
    crash reports."""
    home = str(Path.home())
    if len(home) >= 3:
        text = text.replace(home, "~").replace(home.replace("\\", "/"), "~")
    return _USER_DIR.sub(lambda m: m.group(1).replace("\\", "/") + "~", text)


def crash_summary(path: Path) -> dict:
    """The header fields of a report (kind, version, os, renderer, gpu, scene...)."""
    info: dict = {}
    try:
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("[") or not line.strip():
                if info:
                    break
                continue
            k, _, v = line.partition(": ")
            if v and k not in info:
                info[k] = scrub_paths(v)
    except OSError:
        pass
    return info


def issue_url(path: Path) -> str:
    """A new-issue URL (crash.yml form) with a short summary filled in. The report itself is
    attached by the user; nothing is sent from here."""
    from urllib.parse import quote
    i = crash_summary(path)
    kind = i.get("kind", "crash")
    summary = (f"Kind: {kind} ({i.get('detail', '')})\nVersion: {i.get('version', '?')}\n"
               f"OS: {i.get('os', '?')}\nRenderer: {i.get('renderer', '?')}\nGPU: {i.get('gpu', '?')}\n"
               f"Report file: {path.name} (attached below)")
    return (f"{ISSUES_URL}?template=crash.yml&title={quote('[crash] ' + kind + ' ' + i.get('version', ''))}"
            f"&summary={quote(summary)}")


def renderer_report(data: Path, since: float = 0.0):
    """After a game run: (path, result) when the game wrote <data>/logs/renderer.log in this run
    (newer than `since`) and Vulkan did not start -- the game ran the software renderer (or, with
    --renderer vulkan, did not run); else None."""
    path = data / "logs" / "renderer.log"
    try:
        if path.stat().st_mtime < since - 2:
            return None
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines()[:12]:
            if line.startswith("result: "):
                result = line[8:].strip()
                return (path, result) if result.startswith(("software-fallback", "failed")) else None
    except OSError:
        pass
    return None


def renderer_issue_url(path: Path, result: str) -> str:
    """A new-issue URL for a Vulkan that did not start (no form: a plain title and summary). The
    report is attached by the user; nothing is sent from here."""
    from urllib.parse import quote
    info = {}
    try:
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines()[:6]:
            k, _, v = line.partition(": ")
            if v:
                info[k] = scrub_paths(v)
    except OSError:
        pass
    summary = (f"Vulkan did not start ({result}).\nVersion: {info.get('version', '?')}\n"
               f"Report file: {path.name} (attach it below)\n")
    return f"{ISSUES_URL}?title={quote('[vulkan] did not start ' + info.get('version', ''))}&body={quote(summary)}"


def backup_save(data: Path, disc_id: Optional[str] = None) -> Path:
    import es_prepare
    src = es_prepare.save_file(data, disc_id)
    if not src.exists():
        raise FileNotFoundError(t("main.backup_none"))
    dst_dir = data / "save-backups"
    dst_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime('%Y%m%d-%H%M%S')
    dst, n = dst_dir / f"SD-{stamp}.BIN", 1
    while dst.exists():
        n += 1
        dst = dst_dir / f"SD-{stamp}-{n}.BIN"
    shutil.copy2(src, dst)
    # The Respect records (<data>/es_scores.json) are part of the save: back them up together.
    scores = data / "es_scores.json"
    if scores.exists():
        shutil.copy2(scores, dst_dir / (dst.stem.replace("SD-", "ES-scores-") + ".json"))
    return dst


def _show_error(msg: str) -> None:
    """A window-less launch has no console: show the message in a dialog."""
    try:
        import tkinter
        from tkinter import messagebox
        root = tkinter.Tk()
        root.withdraw()
        messagebox.showerror(t("app.title"), msg)
        root.destroy()
    except Exception:                                # noqa: BLE001
        pass


class ProgressLines:
    """`--progress-lines`: the preparation as `progress <0..1> <step>` lines on stdout, the protocol of
    RecompLauncher's window-less setup step. A line is printed when the step changes or the fraction
    moves by half a percent, so a long compile still prints now and then without flooding."""

    def __init__(self, out=None, lo: float = 0.0, hi: float = 1.0):
        self.out = out or sys.stdout
        self.name = ""
        self.last = -1.0
        self.lo, self.hi = lo, hi       # the share of the bar this phase takes (preparing, then the AI pack)
        self.text = ""

    def step(self, name: str) -> None:
        if name != self.name:
            self.name = name
            self.last = -1.0

    def progress(self, f: float, _what: str = "") -> None:
        f = max(0.0, min(1.0, f))
        if f - self.last >= 0.005 or f >= 1.0 > self.last:
            self.emit(f, t("prepare.step." + self.name) if self.name else "")

    def emit(self, f: float, text: str) -> None:
        self.last = f
        print(f"progress {self.lo + f * (self.hi - self.lo):.3f} {text}".rstrip(), file=self.out, flush=True)


def _open_window(data: Path, kit: Path, jobs: int) -> bool:
    """Open the launcher window instead of failing; False when there is no display or no Tk."""
    if sys.platform.startswith("linux") and not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        return False
    try:
        import tkinter  # noqa: F401  es_gui imports it lazily
        import es_gui
    except ImportError:
        return False
    es_gui.run_gui(data, kit, jobs)
    return True


def _build_textures(data: Path, kit: Path, cfg: dict, a, lines=None) -> int:
    """`--build-textures`: the AI pack from the player's disc (or the textures the game queued). With
    `lines` (a ProgressLines) the progress goes to stdout as RecompLauncher's `progress` lines."""
    import es_prepare
    import es_texpack
    ed = a.edition or es_edition.DEFAULT       # the pack is shared; the dump is made with this edition's game
    prep = es_prepare.Preparer(es_prepare.PrepareOptions(iso=Path("."), data_dir=es_edition.edition_dir(data, ed), kit_dir=kit,
                                                         edition=ed, root=data))
    if not prep.is_prepared():
        print(t("texpack.not_ready"), file=sys.stderr)
        return 2
    if not es_texpack.platform_key():
        print(t("texpack.unsupported", arch=es_texpack.arch_name()), file=sys.stderr)
        return 1
    queue = es_texpack.pack_built(data) and not es_texpack.needs_rebuild(data, cfg)
    if not queue and not es_texpack.vulkan_present():
        print(t("texpack.no_vulkan"), file=sys.stderr)
        return 1
    if lines:
        progress = lambda f: lines.emit(f, lines.text)                      # noqa: E731
        step = lambda s: setattr(lines, "text", t("texpack.step." + s))     # noqa: E731
    else:
        progress = lambda f: print(f"\r{f * 100:5.1f}%", end="", file=sys.stderr, flush=True)   # noqa: E731
        step = lambda s: print("\n" + t("texpack.step." + s), file=sys.stderr)                  # noqa: E731
    job = es_texpack.Job(data, prep.game_exe(), cfg, progress=progress, step=step,
                         log=lambda s: print(s, file=sys.stderr), edition=ed)
    try:
        n = job.run_queue() if queue else job.run()
    except es_texpack.Cancelled:
        print("\n" + t("texpack.cancelled"), file=sys.stderr)
        return 1
    except Exception as e:                        # noqa: BLE001
        print("\n" + t("texpack.failed", error=str(e)), file=sys.stderr)
        return 1
    cfg["texpack"] = "on"
    save_config(data, cfg)
    print("\n" + t("texpack.done", count=n), file=sys.stderr if lines else sys.stdout)
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="EmotionalSense-P3", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--iso", type=Path, help="the game image: an .iso, .chd (chdman createdvd/createcd) or .cso, or a folder that holds the extracted PSP_GAME")
    ap.add_argument("--prepare", action="store_true", help="prepare the game (needs --iso the first time)")
    ap.add_argument("--run", action="store_true", help="run the prepared game")
    ap.add_argument("--calibrate", action="store_true", help="run the game into its audio/video calibration (docs/calibration.md)")
    ap.add_argument("--backup-save", action="store_true")
    ap.add_argument("--import-save", type=Path, metavar="PATH", help="import a PSP or PPSSPP save (its folder or SD.BIN) into --edition")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--gui-smoke", action="store_true", help="open the window briefly, press keys, exit")
    ap.add_argument("--data", type=Path)
    ap.add_argument("--edition", default=None, metavar="KEY",
                    help="which edition's folder to prepare or run (kr100, kr102, jp, us100, us101, us200); "
                         "kr100 is the data folder itself, the others live in <data>/editions/<key>. Default: kr100 "
                         "to prepare, the edition played last to run")
    ap.add_argument("--kit", type=Path)
    ap.add_argument("--lang", default=None)
    ap.add_argument("--confirm", choices=CONFIRM_VALUES, default="",
                    help="which button confirms in the game's menus (default: the saved option; auto follows the language)")
    ap.add_argument("--update", type=Path, metavar="PBOOT",
                    help="prepare an update as its own edition (kr102, us101): the PBOOT.PBP, or the folder that holds PSP/GAME/<ID>/PBOOT.PBP "
                         "and DATA.TPA; its base edition (kr100, us100) must be prepared first")
    ap.add_argument("--remove-update", action="store_true",
                    help="with --edition kr102 or us101: remove the update edition's game, code and files (saves and scores stay)")
    ap.add_argument("--build-textures", action="store_true", help="build the AI texture pack from your disc (downloads the tools, about 120 MB), or, if it exists, add the textures the game queued")
    ap.add_argument("--migrate-legacy", action="store_true",
                    help="copy (never move) data of older versions from their old folders into the data folder")
    ap.add_argument("--verbose", "-v", action="store_true",
                    help="print progress and the game's diagnostic log (nothing is printed by default but errors)")
    ap.add_argument("--sync-log", action="store_true",
                    help="with --run: write the clock/vblank/audio diagnostic log to <data>/logs/sync-<time>.log "
                         "(also on when EMOTIONALSENSE_SYNC_LOG=1)")
    ap.add_argument("--progress-lines", action="store_true",
                    help="with --prepare: print 'progress <0..1> <step>' lines on stdout for a launcher that runs "
                         "the preparation without a window (RecompLauncher); an already prepared game prints "
                         "'progress 1 ...' and exits at once")
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 4)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--version", action="store_true")
    ap.add_argument("--texpack-auto", choices=APP_UPDATE_VALUES, default=None,
                    help="with the AI pack on, upscale newly found textures in the background while the game runs (on, default) or not (off); "
                         "also EMOTIONALSENSE_TEXPACK_AUTO")
    ap.add_argument("--app-update-check", choices=APP_UPDATE_VALUES, default=None,
                    help="look for a new version of this program (on, default) or not (off); also EMOTIONALSENSE_APP_UPDATE_CHECK")
    ap.add_argument("--check-update", action="store_true",
                    help="print the current and the available version of this program (asks the release page now) and exit")
    ap.add_argument("--keymap", default=None, metavar="SPEC",
                    help="save the keyboard keys (\"cross=z,circle=x\": what differs from the default; \"default\" restores it) and exit; "
                         "actions: " + ", ".join(es_keymap.ACTIONS) + "; Escape, F9, F11 and F12 are reserved")
    ap.add_argument("game_args", nargs="*")
    a = ap.parse_args(argv)
    if a.calibrate:
        a.run, a.game_args = True, [*a.game_args, "--calibrate"]
    vlog = (lambda s: print(s, file=sys.stderr)) if a.verbose else (lambda s: None)

    import es_prepare
    import es_portable
    data = a.data or es_prepare.user_data_dir()
    from es_pipeline import refuse_real_data
    refuse_real_data(data)
    if a.run:
        es_keymap.sync_file(data / "launcher.json")
    cfg = load_config(data)
    es_i18n.set_language(a.lang or cfg["language"])
    kit = a.kit or es_prepare.default_kit()
    if a.edition is None:       # no edition asked: running opens the one played last, everything else is KR 1.00
        a.edition = last_edition(data, cfg, kit) if (a.run or a.build_textures) and not a.prepare and not a.update else es_edition.DEFAULT
        if a.prepare and a.iso and Path(a.iso).is_file():     # the image says which edition it is
            a.edition = es_prepare.disc_edition(a.iso) or a.edition
    try:
        es_edition.check_key(a.edition)
    except es_edition.EditionError as e:
        print(str(e), file=sys.stderr)
        return 1
    edata = es_edition.edition_dir(data, a.edition)     # kr100: the data folder itself
    if not a.version:
        try:
            es_portable.check_writable(data)
            es_portable.apply_env(data)
        except es_portable.PortableError as e:
            print(str(e), file=sys.stderr)
            if not (a.iso or a.prepare or a.run or a.backup_save or a.import_save or a.selftest or a.update or a.remove_update
                    or a.migrate_legacy):
                _show_error(str(e))
            return 1
    if a.app_update_check:
        os.environ["EMOTIONALSENSE_APP_UPDATE_CHECK"] = a.app_update_check
    if a.texpack_auto:
        os.environ["EMOTIONALSENSE_TEXPACK_AUTO"] = a.texpack_auto
    if a.keymap is not None:
        spec = "" if a.keymap.strip().lower() == "default" else a.keymap
        cfg["keymap"] = es_keymap.normalize(spec)
        save_config(data, cfg)
        print(f"keymap: {cfg['keymap'] or 'default'}")
        return 0
    if a.check_update:
        import es_appupdate
        cur = _program_version(kit)
        info = es_appupdate.check(cfg, cur, force=True, log=vlog)
        print(f"{t('appupdate.current')}: {cur}\n{t('appupdate.available')}: {info['version'] if info else '-'}")
        return 0
    if a.migrate_legacy:
        old = es_portable.find_legacy(data)
        if not old:
            print(t("portable.migrate_none"))
            return 0
        n = es_portable.migrate(old, data, log=vlog)
        print(t("portable.migrated", count=n, path=old))
        return 0
    import es_chd
    es_chd.configure(kit)

    if a.version:
        try:
            print("EmotionalSense-P3", json.loads((kit / "manifest.json").read_text())["version_full"])
        except OSError:
            import es_version
            print("EmotionalSense-P3", es_version.VERSION)
        return 0
    if a.selftest:
        try:
            es_prepare.selftest(kit, a.jobs)
        except Exception as e:                       # noqa: BLE001
            print(t("cli.selftest_fail", error=str(e)), file=sys.stderr)
            return 1
        print(t("cli.selftest_ok"))
        return 0
    if a.backup_save:
        try:
            print(t("cli.save_backup", path=backup_save(data)))
            return 0
        except OSError as e:
            print(t("main.backup_failed", error=str(e)), file=sys.stderr)
            return 1
    if a.import_save:
        import es_saveimport
        try:
            backup = es_saveimport.import_save(data, a.edition, a.import_save, kit)
        except es_saveimport.SaveImportError as e:
            print(str(e), file=sys.stderr)
            return 1
        print(t("import.done"))
        if backup:
            print(t("cli.save_backup", path=backup))
        return 0
    if a.build_textures and not a.prepare:      # with --prepare it runs after the preparation, below
        return _build_textures(data, kit, cfg, a)
    if a.remove_update:
        if not es_edition.is_update(a.edition):
            print(t("update.remove_which"), file=sys.stderr)
            return 1
        gone = es_prepare.remove_update_edition(edata)
        print(t("update.removed", edition=a.edition, count=len(gone)))
        return 0
    if a.update:
        from es_pipeline import PipelineError
        try:
            pb = es_prepare.find_pboot(a.update)
            e = es_prepare.update_edition(pb)
        except PipelineError as ex:
            print(str(ex), file=sys.stderr)
            return 1
        if a.edition not in (es_edition.DEFAULT, e.key):     # --edition names the update edition too, but only the right one
            print(t("err.edition_mismatch", found=e.key, edition=a.edition), file=sys.stderr)
            return 1
        a.edition, a.prepare, a.iso = e.key, True, None
        edata = es_edition.edition_dir(data, e.key)
        a.update = pb
    note = update_notice(data, cfg)
    if note:
        print(note, file=sys.stderr)
    if a.prepare or a.run:
        both = a.prepare and a.build_textures
        lines = ProgressLines(lo=0.0, hi=0.5 if both else 1.0) if a.progress_lines and a.prepare else None
        prep = es_prepare.Preparer(es_prepare.PrepareOptions(
            iso=a.iso or Path("."), data_dir=edata, kit_dir=kit, jobs=a.jobs, force=a.force,
            edition=a.edition, update_src=a.update, root=data),
            log=vlog,
            progress=lines.progress if lines else
            (lambda f, s: print(f"\r{f * 100:5.1f}%", end="", file=sys.stderr, flush=True)) if a.verbose
            else (lambda f, s: None),
            step=lines.step if lines else (lambda s: None))
        def textures() -> int:      # `--prepare --build-textures`: the pack follows the preparation (second half of the bar)
            return _build_textures(data, kit, cfg, a, ProgressLines(lo=0.5) if lines else None) if both else 0
        if a.prepare:
            if lines and prep.is_prepared():
                mark_prepared(data, a.edition)
                lines.emit(1.0, t("prepare.step.done"))
                return textures()
            if not a.iso:
                if prep.is_prepared():
                    mark_prepared(data, a.edition)
                    vlog(t("cli.prepared", path=prep.game_exe()))
                    return textures()
                if es_edition.is_update(a.edition) or es_prepare.data_ready(edata, a.edition):   # an update, or the disc is already extracted here: no image needed
                    prep.o.iso = None
                else:
                    import es_portable
                    folder = es_prepare.find_game_folder(es_portable.app_dir(), skip=(es_portable.DATA_NAME,), edition=a.edition)
                    if folder is None:
                        if _open_window(data, kit, a.jobs):   # a frontend (Quiver) started us without a disc: let the player pick one
                            return 0 if prep.is_prepared() else 2
                        print(t("cli.iso_required"), file=sys.stderr)
                        return 2
                    prep.o.iso = folder                  # an extracted game folder next to the program (copied)
            t0 = time.time()
            mark_prepared(data, a.edition, done=False)
            try:
                exe = prep.run()
            except Exception as e:                   # noqa: BLE001
                print(("\n" if a.verbose else "") + t("prepare.failed", error=str(e)), file=sys.stderr)
                return 1
            mark_prepared(data, a.edition)
            vlog(f"\n{t('cli.prepared', path=exe)} ({time.time() - t0:.0f} s)")
            if es_edition.is_update(a.edition):
                saved = es_prepare.copy_base_save(data, es_edition.EDITIONS[a.edition])
                if saved:
                    print(t("update.save_copied", edition=a.edition, base=es_edition.EDITIONS[a.edition].base), file=sys.stderr)
            if both:
                rc = textures()
                if rc:
                    return rc
        if a.run:
            if not prep.is_prepared() and a.edition in rebuildable_editions(data, kit, cfg):
                prep.o.iso = None                    # a new version made the build stale; the disc is extracted: rebuild, no image (round 58)
                mark_prepared(data, a.edition, done=False)
                try:
                    prep.run()
                except Exception as e:               # noqa: BLE001
                    print(t("prepare.failed", error=str(e)), file=sys.stderr)
                    return 1
                mark_prepared(data, a.edition)
            if not prep.is_prepared():
                if _open_window(data, kit, a.jobs):   # not prepared yet: the window prepares and plays
                    return 0
                print(t("cli.not_prepared"), file=sys.stderr)
                return 2
            cmd, env = game_command(prep.game_exe(), data, cfg, a.game_args, a.confirm, a.verbose, a.edition)
            remember_edition(data, cfg, a.edition)
            t_start = time.time()
            p = spawn_game(cmd, env, data, a.sync_log, cfg)
            code = p.wait()
            finish_game(p)
            found = renderer_report(data, t_start)
            if found:
                print(f"{t('renderer.title')}: {scrub_paths(str(found[0]))}", file=sys.stderr)
            return code
        return 0
    import es_gui
    if a.gui_smoke:
        return es_gui.smoke(data, kit)
    return es_gui.run_gui(data, kit, a.jobs)


if __name__ == "__main__":
    sys.exit(main())
