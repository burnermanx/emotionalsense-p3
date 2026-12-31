"""The launcher window: four screens drawn on one Tk Canvas.

The look is es_theme (original art, see L2.6). Every screen is composed as a
Pillow image and shown on the Canvas; Tk supplies the window, the keyboard, the
timer and the file dialogs. Because a frame is only an image, screenshots and
tests need no display (`python3 es_gui.py --shots DIR`).

Screens: SETUP (choose the ISO), LOADING (prepare), PLAY, OPTIONS.
Keyboard: arrows move / change, Enter = OK, Esc = back. Gamepad (es_pad):
d-pad / stick move, and the south and east buttons are OK and Back according to
the "confirm button" option (circle or cross, auto by language). Titles of screens keep
their English stylised names in every language, like the game's own menus;
everything else is translated (es_i18n).
"""

from __future__ import annotations

import base64
import io
import json
import re
import os
import queue
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Callable, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
import es_appupdate  # noqa: E402
import es_edition  # noqa: E402
import es_keymap  # noqa: E402
import es_i18n  # noqa: E402
import es_theme as th  # noqa: E402
from es_i18n import t  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

W, H = th.W, th.H
PAD_POLL_MS = 8          # pad polled ~120 Hz: a press is seen well inside one 60 Hz frame
SCALES = ["auto", "native", "1", "2", "3", "4", "5", "6", "7", "8"]
RENDERERS = ["auto", "vulkan", "software"]
KEY_TRIMS = ["default", "0", "256", "512", "1024"]


def es_texpack_model(cfg: dict) -> str:
    import es_texpack
    return es_texpack.wanted_model(cfg)


def short_path(p: Path, width_px: int, ui=None, size: int = 19) -> str:
    """A path that fits `width_px`: the home folder becomes ~ (Linux/macOS), and
    when it is still too long the middle is replaced by an ellipsis, keeping
    the beginning and the last two folders."""
    s = str(p)
    home = str(Path.home())
    if not sys.platform.startswith("win") and s.startswith(home):
        s = "~" + s[len(home):]
    f = th.font_for(es_i18n.language(), size) if ui is not None else None
    fits = (lambda x: f.getlength(x) <= width_px) if f else (lambda x: len(x) * size * 0.55 <= width_px)  # noqa: E731
    if fits(s):
        return s
    parts = s.replace("\\", "/").split("/")
    sep = "\\" if "\\" in s else "/"
    tail = sep.join(parts[-2:])
    head = parts[0] or sep
    for n in range(len(parts) - 3, 0, -1):
        cand = sep.join(parts[:n]) + sep + "..." + sep + tail
        if fits(cand):
            return cand
    return head + sep + "..." + sep + tail


def open_folder(p: Path) -> None:
    """Show a folder in the system file manager."""
    p.mkdir(parents=True, exist_ok=True)
    if sys.platform.startswith("win"):
        os.startfile(str(p))                                   # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(p)])
    else:
        import es_env
        subprocess.Popen(["xdg-open", str(p)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         env=es_env.child_env())


PSP_SYMBOLS = ("up", "down", "left", "right", "cross", "circle", "square", "triangle")


def draw_psp_symbol(d, act: str, x: int, y: int, s: int, col) -> None:
    """A PSP button as its symbol, in an s x s box at (x, y): the d-pad arrows and the four face shapes."""
    w = max(2, s // 8)
    if act == "cross":
        d.line([x + 3, y + 3, x + s - 3, y + s - 3], fill=col, width=w)
        d.line([x + s - 3, y + 3, x + 3, y + s - 3], fill=col, width=w)
    elif act == "circle":
        d.ellipse([x + 2, y + 2, x + s - 2, y + s - 2], outline=col, width=w)
    elif act == "square":
        d.rectangle([x + 3, y + 3, x + s - 3, y + s - 3], outline=col, width=w)
    elif act == "triangle":
        d.polygon([(x + s // 2, y + 2), (x + s - 2, y + s - 4), (x + 2, y + s - 4)], outline=col, width=w)
    else:                                   # a filled arrow head pointing the d-pad's way
        c = s // 2
        pts = {"up": [(c, 2), (s - 2, c + 4), (2, c + 4)], "down": [(c, s - 2), (s - 2, c - 4), (2, c - 4)],
               "left": [(2, c), (c + 4, 2), (c + 4, s - 2)], "right": [(s - 2, c), (c - 4, 2), (c - 4, s - 2)]}[act]
        d.polygon([(x + px, y + py) for px, py in pts], fill=col)


# The option tabs (round 41e): name, rows. LB/RB and LT/RT (pad), Q/E or Ctrl+Tab (keyboard) switch.
OPTION_TABS = (
    ("video", ("scale", "present_filter", "aa", "start_mode", "refresh", "vrr", "high_fps", "high_fps_effects",
               "video_upscale", "bga_smooth", "renderer")),
    ("audio", ("audio_output", "audio_buf", "keysounds", "audio_offset", "video_offset", "calibrate")),
    ("textures", ("texpack", "texpack_model", "texpack_auto", "tex_upscale")),
    ("controls", ("confirm", "button_style", "triggers_2t", "keymap", "padmap", "key_trim")),
    ("rules", ("speed", "score", "fever", "unlock", "unlock_items")),
    ("general", ("language", "app_update_check", "restore")),
)


class Ui:
    """State and drawing, no Tk."""

    def __init__(self, data: Path, kit: Path, jobs: int = 4):
        import es_main
        import es_prepare
        self.es_main, self.es_prepare = es_main, es_prepare
        self.data, self.kit, self.jobs = data, kit, jobs
        import es_chd
        es_chd.configure(kit)
        self.cfg = es_main.load_config(data)
        es_i18n.set_language(self.cfg["language"])
        self.edition = es_main.last_edition(data, self.cfg, kit)    # the edition played last, when still prepared
        self.upd_edition: Optional[str] = None     # set_update: the update edition about to be prepared (its PBOOT.PBP in self.upd_src)
        self.upd_src: Optional[Path] = None
        self.upd_text = ""                         # setup screen: what the chosen update was recognized as
        self.prep_edition = es_edition.DEFAULT
        self.rebuild: list = []          # editions to rebuild without an image (discover_sources)
        self.iso_edition = es_edition.DEFAULT      # set_iso: the edition of the chosen image
        self.screen = "setup"
        self.sel = {"setup": 0, "play": 0, "options": 0, "loading": 0, "texpack": 0, "invite": 0, "calib_prompt": 0, "appupdate": 0, "keymap": 0, "manage": 0}
        self.km_capture = False             # keymap screen: the next key (or button) pressed is the answer
        self.km_pad = False                 # the screen shows the controller map, not the keyboard's
        self.tab = 0                        # options tab (index in OPTION_TABS)
        self.iso: Optional[Path] = None
        self.iso_status = ("", "")          # (kind ok|err|"", text)
        self.setup_back = False             # the setup screen was opened from the play screen (round 55): back returns there
        self.message = ""
        self.progress = 0.0
        self.step = ""
        self.running: Optional[subprocess.Popen] = None
        self.asset_cache = None
        self.text_cache: dict = {}
        self.prev_img: Optional[Image.Image] = None
        self.trans_t0 = 0.0
        self.dirty = True
        self.cancel_flag = False
        self.tp_state = "confirm"           # texpack screen: confirm, working, done
        self.calib_next: Optional[str] = None   # a preparation just ended: the screen that follows the calibration offer
        self.tp_text = ""
        self.au_later = False               # "Later": the notice is off until the next start
        self.tp_mode = "build"              # "build": the whole pack; "queue": only the textures the game queued

    # -- assets ---------------------------------------------------------------

    def assets(self) -> dict:
        if self.asset_cache is None:
            g = th.assets_dir() / "generated"
            try:
                self.asset_cache = {k: Image.open(g / f"{k}.png").convert("RGBA")
                                    for k in ("bg", "header", "band")}
            except OSError:
                self.asset_cache = th.render_assets()
        return self.asset_cache

    def text(self, s: str, size: int, color=th.WHITE, kind: str = "ui", lang: Optional[str] = None,
             **kw) -> Image.Image:
        lang = lang or es_i18n.language()
        key = (s, size, tuple(color), kind, lang, tuple(sorted(kw.items())))
        im = self.text_cache.get(key)
        if im is None:
            if "slant" not in kw and kind == "ui" and lang in ("ja", "ko"):
                kw["slant"] = 0.16               # the CJK faces are upright: slant them like the Latin italic
            im = th.text_image(s, th.font_for(lang, size, kind), color, **kw)
            self.text_cache[key] = im
        return im

    def wrap(self, s: str, size: int, width: int) -> List[str]:
        f = th.font_for(es_i18n.language(), size)
        lines, cur = [], ""
        cjk = es_i18n.language() in ("ja", "ko")
        width -= 40 if cjk else 0            # the slanted CJK type leans out of its box
        # CJK text breaks anywhere, but a Latin word or a number stays whole (spaces are kept as characters)
        tokens = re.findall(r"[A-Za-z0-9_.,:;%/+\-()\[\]]+|.", s) if cjk else s.split(" ")
        for tok in tokens:
            trial = cur + ("" if cjk else " " if cur else "") + tok
            if f.getlength(trial) <= width or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = tok
        if cur:
            lines.append(cur)
        return lines

    # -- drawing --------------------------------------------------------------

    def _title(self, img, header: str, chrome: str, accent: str, accent_col):
        a = self.assets()
        img.alpha_composite(a["header"], (0, 26))
        img.alpha_composite(self.text(header, 24, th.WHITE, kind="title", slant=0.0), (22, 31))
        c = self.text(chrome, 66, kind="title", chrome=True)
        img.alpha_composite(c, (50, 78))
        img.alpha_composite(self.text(accent, 66, accent_col, kind="title", stroke=(0, 0, 0)),
                            (50 + c.width - 14, 78))

    def _panel(self, img, x, y, w, h, lines, size=19, color=th.WHITE, accent=th.CYAN):
        img.alpha_composite(th.render_panel(w, h, accent=accent), (x, y))
        yy = y + 12
        for ln, col in lines:
            img.alpha_composite(self.text(ln, size, col), (x + 20, yy))
            yy += size + 9

    def confirm_mode(self) -> str:
        """circle or cross, from the option (auto follows the language)."""
        return self.es_main.resolve_confirm(self.cfg.get("confirm", "auto"), es_i18n.language())

    pad_style = None       # style of the controller that pressed last (set by the window, es_pad.Pad.kind)

    def button_style(self) -> str:
        """playstation | xbox | steamdeck | switch: the option, or (auto) the last controller used."""
        import es_buttons
        return es_buttons.resolve_style(str(self.cfg.get("button_style", "auto")), self.pad_style)

    def button_name(self, position: str) -> str:
        import es_buttons
        return es_buttons.letter_of(self.button_style(), position)

    def _footer(self, img, back=True, ok=True, move=True):
        import es_buttons
        d = th.SmoothDraw(img)
        x = 56
        y = H - 40
        label = lambda s: self.text(s, 17, th.WHITE)  # noqa: E731
        style = self.button_style()
        mode = self.confirm_mode()

        def glyph(x, action):
            # the symbol or letter of the button that runs this action (confirm option composed in)
            pos, letter, col = es_buttons.action_face(style, action, mode)
            if letter:
                d.ellipse([x, y, x + 20, y + 20], fill=(16, 16, 16), outline=(70, 70, 70))
                im = self.text(letter, 16, tuple(col), kind="title", slant=0.0)
                img.alpha_composite(im, (x + 10 - im.width // 2, y + 10 - im.height // 2))
            elif pos == "circle":
                d.ellipse([x, y, x + 20, y + 20], outline=th.WHITE, width=3)
            else:
                d.line([x + 2, y + 2, x + 18, y + 18], fill=th.WHITE, width=3)
                d.line([x + 18, y + 2, x + 2, y + 18], fill=th.WHITE, width=3)
        if ok:
            glyph(x, "ok")
            im = label(t("nav.ok") + "  Enter")
            img.alpha_composite(im, (x + 28, y - 3))
            x += 28 + im.width + 26
        if back:
            glyph(x, "back")
            im = label(t("nav.back") + "  Esc")
            img.alpha_composite(im, (x + 28, y - 3))
            x += 28 + im.width + 26
        if move:
            for dy, pts in ((1, [(x + 10, y), (x + 1, y + 9), (x + 19, y + 9)]),
                            (0, [(x + 10, y + 20), (x + 1, y + 11), (x + 19, y + 11)])):
                d.polygon(pts, fill=th.WHITE)
            img.alpha_composite(label(t("nav.move")), (x + 28, y - 3))

    def item_window(self, n, sel, y0, step):
        """(first row, rows drawn): the rows end above the footer (a row is 34 px tall, its band reaches 20 px further); more than fit scroll with the selection."""
        vis = max(1, min(n, (H - 94 - y0) // step + 1))
        return min(max(sel - vis + 1, 0), n - vis), vis

    def _items(self, img, items, sel, y0=268, step=58, x=56, width=620):
        a = self.assets()
        first, vis = self.item_window(len(items), sel, y0, step)
        for j, (label, enabled) in enumerate(items[first:first + vis]):
            i, y = first + j, y0 + j * step
            if i == sel:
                img.alpha_composite(a["band"], (x - 24, y - 16))
                col = th.WHITE if enabled else (170, 180, 175)
            else:
                col = th.DIM if enabled else (62, 68, 72)
            img.alpha_composite(self.text(label, 30, col), (x + 8, y - 2))

    def compose(self) -> Image.Image:
        img = self.assets()["bg"].copy()
        getattr(self, "draw_" + self.screen)(img)
        self._version_mark(img)
        return img

    def _version_mark(self, img):
        """Small and dim in the bottom-right corner of every screen."""
        im = self.text(t("main.version", version=self._version()), 14, th.DIM)
        img.alpha_composite(im, (W - 24 - im.width, H - 34))

    def draw_setup(self, img):
        self._title(img, "SETUP", "GAME ", "DISC", th.LIME)
        kind, status = self.iso_status
        lines = [(ln, th.WHITE) for ln in self.wrap(t("welcome.body"), 19, 800)]
        if self.es_prepare_ready():
            lines.append((t("welcome.have_game"), th.LIME))
        stat = status or t("welcome.no_iso")
        for ln in self.wrap(stat, 19, 800)[:2]:
            lines.append((ln, th.LIME if kind == "ok" else (255, 110, 110) if kind == "err" else th.DIM))
        if kind == "ok" and self.update_of(self.iso_edition) is None:
            lines.append((t("welcome.no_update"), th.DIM))
        elif self.upd_text:
            lines.append((self.upd_text, th.LIME))
        if self.setup_update_ok():
            lines += [(ln, th.DIM) for ln in self.wrap(t("welcome.update_hint"), 17, 800)[:1]]
        self._panel(img, 56, 168, 848, 24 + len(lines) * 28, lines)
        items = [(t("welcome.browse"), True), (t("welcome.update"), self.setup_update_ok()), (t("welcome.continue"), kind == "ok")]
        self._items(img, items, self.sel["setup"], y0=300 + max(0, len(lines) - 4) * 28, step=58 if len(lines) < 7 else 44)
        if self.message:
            img.alpha_composite(self.text(self.message, 17, (255, 110, 110)), (56, H - 78))
        self._footer(img, back=self.setup_back)

    def discover_sources(self, base=None):
        """Nothing to ask when the disc is already on disk: "data" = <data>/disc holds the extracted
        disc (only the steps after the extraction are needed), "folder" = an extracted game folder
        next to the program (offered as the source, copied, never moved), else None."""
        if self.es_prepare_ready():
            return None
        self.rebuild = self.es_main.rebuildable_editions(self.data, self.kit, self.cfg)
        if self.rebuild:                # round 58: a new version made every edition stale; their discs are extracted: rebuild them all
            self.edition = self.rebuild[0]
            return "rebuild"
        if self.es_prepare.data_ready(self.data):
            return "data"
        import es_portable
        f = self.es_prepare.find_game_folder(base or es_portable.app_dir(), skip=(es_portable.DATA_NAME,))
        if f is None:
            return None
        self.iso = f
        self.iso_status = ("ok", t("welcome.folder_found", name=f.name))
        self.sel["setup"] = 2
        self.dirty = True
        return "folder"

    def edata(self) -> Path:
        return es_edition.edition_dir(self.data, self.edition)

    def es_prepare_ready(self) -> bool:
        try:
            return self.es_prepare.Preparer(self.es_prepare.PrepareOptions(
                iso=Path("."), data_dir=self.edata(), kit_dir=self.kit, edition=self.edition, root=self.data)).is_prepared()
        except Exception:               # noqa: BLE001
            return False

    def draw_loading(self, img):
        self._title(img, "LOADING", "BUILD ", "%d%%" % int(self.progress * 100), th.CYAN)
        d = th.SmoothDraw(img)
        x0, x1, y = 56, 904, 330
        d.rectangle([x0, y, x1, y + 6], fill=(30, 36, 40, 255))
        fx = x0 + int((x1 - x0) * self.progress)
        if fx > x0:
            bar = th.hgradient(fx - x0, 6, [(0, th.GREEN + (255,)), (1, th.CYAN + (255,))])
            img.alpha_composite(bar, (x0, y))
            glow = Image.new("RGBA", (fx - x0 + 20, 30), (0, 0, 0, 0))
            ImageDraw.Draw(glow).rectangle([10, 12, fx - x0 + 10, 18], fill=th.CYAN + (90,))
            from PIL import ImageFilter
            img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(6)), (x0 - 10, y - 12))
        step = t("prepare.step." + self.step) if self.step else ""
        img.alpha_composite(self.text(step, 32, th.WHITE), (56, 270))
        lines = [] if self.step == "appupdate" else [(ln, th.WHITE) for ln in self.wrap(t("prepare.first_run"), 19, 800)]
        if self.message:
            lines += [(ln, (255, 110, 110)) for ln in self.wrap(self.message, 19, 800)]
        self._panel(img, 56, 372, 848, 24 + len(lines) * 28, lines)
        self._footer(img, ok=False, move=False)

    def edition_name(self, key: str) -> str:
        return t("edition." + key)

    def play_items(self) -> list:
        """(id, label) of the play screen's rows: the edition picker and the update row only when they have something to offer."""
        rows = [("play", t("main.play"))]
        au = self.app_update_offer()
        if au:
            rows.append(("au_open", t("appupdate.open", version=au["version"])))
        if len(self.es_main.prepared_editions(self.data, self.kit)) > 1:
            rows.append(("edition", t("main.edition", name=self.edition_name(self.edition))))
        return rows + [("options", t("main.options")), ("manage", t("main.manage")), ("quit", t("main.quit"))]

    def manage_items(self) -> list:
        """(id, label) of the "Disc and save" screen (round 57): what used to crowd the play screen."""
        rows = []
        if self.es_main.prepared_editions(self.data, self.kit):     # round 55: another disc can be prepared at any time
            rows.append(("other_disc", t("main.other_disc")))
        if self.es_main.preparable_updates(self.data, self.kit):
            rows.append(("update", t("main.update")))
        return rows + [("save", t("main.save")), ("open_save", t("main.open_save")), ("import_save", t("main.import_save"))]

    def app_update_offer(self) -> Optional[dict]:
        """The new version of this program to announce on the play screen (round 52): known, not skipped, not put off."""
        return None if self.au_later else es_appupdate.pending(self.cfg, self.program_version())

    def au_rows(self) -> list:
        """(id, label) of the update screen: Update (unless the RecompLauncher or a source checkout installs), Later, Skip this version."""
        au = self.app_update_offer()
        rows = [("au_update", t("appupdate.update", version=au["version"]))] if au and es_appupdate.can_apply() and au.get("url") else []
        return rows + [("au_later", t("appupdate.later")), ("au_skip", t("appupdate.skip"))]

    def draw_appupdate(self, img):
        self._title(img, "UPDATE", "EMOTIONALSENSE-", "P3", th.CYAN)
        au = self.app_update_offer() or {}
        lines = [(t("appupdate.banner", version=au.get("version", ""), current=self.program_version()), th.LIME)]
        lines += [(ln, th.WHITE) for ln in self.wrap(au.get("notes", "").replace("\n", " "), 17, 800)[:5]]
        self._panel(img, 56, 176, 848, 24 + len(lines) * 28, lines)
        self._items(img, [(label, True) for _, label in self.au_rows()], self.sel["appupdate"], y0=210 + len(lines) * 28 + 40, step=42)
        self._footer(img, back=True)

    def program_version(self) -> str:
        return self.es_main._program_version(self.kit)

    def save_of(self) -> Path:
        return self.es_prepare.save_file(self.edata(), es_edition.EDITIONS[self.edition].disc_id)

    def import_save(self, host) -> None:
        import es_saveimport as si
        if host.running and host.running.poll() is None:      # the game would write over it
            self.message = t("import.running")
            return
        p = host.ask_save(si.ppsspp_dirs())
        if not p or (self.save_of().is_file() and not host.confirm(t("import.confirm"))):
            return
        try:
            backup = si.import_save(self.data, self.edition, Path(p), self.kit)
        except si.SaveImportError as e:
            self.message = str(e)
            return
        self.message = t("import.done") + (" " + t("main.backup_done", path=backup) if backup else "")

    def cycle_edition(self, d: int) -> None:
        keys = self.es_main.prepared_editions(self.data, self.kit)
        if self.edition in keys and len(keys) > 1:
            self.edition = keys[(keys.index(self.edition) + d) % len(keys)]
            self.message = ""

    def set_update(self, p: Path) -> bool:
        """An update chosen (its PBOOT.PBP or the folder that holds it): remember which edition it is. False and a message when not."""
        from es_pipeline import PipelineError
        try:
            pb = self.es_prepare.find_pboot(p)
            e = self.es_prepare.update_edition(pb)
            if not self.es_main.edition_prepared(self.data, e.base, self.kit):
                raise PipelineError(t("update.base_missing", edition=e.base, update=e.key))
        except PipelineError as ex:
            self.message = str(ex)
            return False
        self.upd_edition, self.upd_src = e.key, pb
        return True

    def finish_prepare(self) -> None:
        """A preparation ended well: the new edition becomes the current one; a new update edition gets the base's save
        (with a backup of it), as the CLI does."""
        e = es_edition.EDITIONS[self.prep_edition]
        self.edition = e.key
        self.upd_edition = self.upd_src = None
        self.rebuild = []
        if e.base and self.es_prepare.copy_base_save(self.data, e):
            self.message = t("update.save_copied", edition=e.key, base=e.base)

    def draw_play(self, img):
        self._title(img, "PLAY", "EMOTIONALSENSE-", "P3", th.CYAN)
        lines = [(t("main.save_path", path=short_path(self.save_of().parent, 760, self)), th.WHITE)]
        if self.message:
            for ln in self.wrap(self.message, 19, 800)[:4]:
                lines.append((ln, th.LIME))
        self._panel(img, 56, 176, 848, 24 + len(lines) * 28, lines)
        self._menu(img, self.play_items(), "play", len(lines))

    def _menu(self, img, rows, screen, nlines, back=False):
        items = [(label, True) for _, label in rows]
        self._items(img, items, self.sel[screen], y0=262 + max(0, nlines - 1) * 28, step=42 if len(items) < 6 else 36)
        self._footer(img, back=back)

    def draw_manage(self, img):
        self._title(img, "DISC", "DISC AND ", "SAVE", th.CYAN)
        lines = [(t("main.save_path", path=short_path(self.save_of().parent, 760, self)), th.WHITE)]
        for ln in self.wrap(self.message, 19, 800)[:4] if self.message else []:
            lines.append((ln, th.LIME))
        self._panel(img, 56, 176, 848, 24 + len(lines) * 28, lines)
        self._menu(img, self.manage_items(), "manage", len(lines), back=True)

    def _version(self) -> str:
        try:
            return json.loads((self.kit / "manifest.json").read_text())["version_full"]
        except (OSError, ValueError, KeyError):
            import es_version                       # first run, no kit yet: the launcher's own
            return es_version.VERSION

    def options_rows(self):
        """The rows of the current tab."""
        keys = OPTION_TABS[self.tab][1]
        every = {r[0]: r for r in self.all_option_rows()}
        return [every[k] for k in keys]

    def offset_label(self, key: str) -> str:
        n = self.es_main.offset_value(key, self.cfg.get(key, 0))
        return f"{n:+d} ms" if n else "0 ms"

    def all_option_rows(self):
        c = self.cfg
        on = lambda v: t("options.on") if v else t("options.off")  # noqa: E731
        lang = c["language"]
        rows = [
            ("language", t("options.language"), t("options.auto") if lang == "auto" else es_i18n.NAMES[lang]),
            ("scale", t("options.scale"), t("options.auto") if c["scale"] == "auto" else c["scale"] if c["scale"] == "native" else f"{c['scale']}x"),
            ("present_filter", t("options.present"), t("options.present." + str(c.get("present_filter", "sharp")))),
            ("aa", t("options.aa"), t("options.aa." + str(c.get("aa", "off")))),
            ("tex_upscale", t("options.tex_upscale"), t("options.tex_upscale." + str(c.get("tex_upscale", "off")))),
            ("high_fps", t("options.high_fps"), t("options." + str(c.get("high_fps", "auto")))),
            ("high_fps_effects", t("options.high_fps_effects"), on(c.get("high_fps_effects", "on") == "on")),
            ("keysounds", t("options.keysounds"), t("options.keysounds." + str(c.get("keysounds", "buttons")))),
            ("audio_offset", t("options.audio_offset"), self.offset_label("audio_offset")),
            ("video_offset", t("options.video_offset"), self.offset_label("video_offset")),
            ("vrr", t("options.vrr"), t("options." + str(c.get("vrr", "auto")))),
            ("audio_output", t("options.audio_output"), t("options.audio_output." + str(c.get("audio_output", "stereo")))),
            ("audio_buf", t("options.audio_buf"), self.audio_buf_label()),
            ("unlock", t("options.unlock"), on(c["unlock"])),
            ("unlock_items", t("options.items"), on(c["unlock_items"])),
            ("key_trim", t("options.key_trim"), t("options.auto") if c["key_trim"] == "default" else str(c["key_trim"])),
            ("confirm", t("options.confirm"), self.confirm_label()),
            ("button_style", t("options.buttons"), t("options.buttons." + str(c.get("button_style", "auto")))),
            ("start_mode", t("options.startmode"), t("options.startmode." + str(c.get("start_mode", "last")))),
            ("refresh", t("options.refresh"), t("options.refresh." + str(c.get("refresh", "native")))),
            ("fever", t("options.fever"), t("options.fever." + str(c.get("fever", "respect")))),
            ("score", t("options.score"), t("options.score." + str(c.get("score", "respect")))),
            ("speed", t("options.speed"), t("options.speed." + str(c.get("speed", "respect")))),
            ("keymap", t("options.keyboard"), self.keymap_summary()),
            ("padmap", t("options.controller"), self.padmap_summary()),
            ("triggers_2t", t("options.triggers"), t("options.triggers." + str(c.get("triggers_2t", "stick")))),
            ("video_upscale", t("options.video_upscale"), t("options." + str(c.get("video_upscale", "on")))),
            ("bga_smooth", t("options.bga"), t("options.bga." + str(c.get("bga_smooth", "0")))),
            ("renderer", t("options.renderer"), t("options.auto") if c["renderer"] == "auto" else c["renderer"]),
            ("app_update_check", t("options.app_update"), t("options." + str(c.get("app_update_check", "on")))),
            ("restore", t("options.restore"), ""),
            ("calibrate", t("options.calibrate"), ""),
        ]
        rows.append(("texpack", t("options.texpack"), self.texpack_label()))
        rows.append(("texpack_model", t("options.texpack_model"), t("options.texpack_model." + es_texpack_model(c))))
        rows.append(("texpack_auto", t("options.texpack_auto"), t("options." + str(c.get("texpack_auto", "on")))))
        return rows

    # -- keyboard map (round 53) ------------------------------------------------

    def audio_buf_label(self) -> str:
        v = str(self.cfg.get("audio_buf", "auto"))
        return v + " ms" if v.isdigit() else t("options.audio_buf." + v)

    def keymap_summary(self) -> str:
        n = len(es_keymap.serialize(es_keymap.parse(str(self.cfg.get("keymap", "")))).split(",")) if self.cfg.get("keymap") else 0
        return t("options.keyboard.custom", count=n) if n else t("options.keyboard.default")

    def padmap_summary(self) -> str:
        spec = str(self.cfg.get("padmap", ""))
        return t("options.keyboard.custom", count=len(spec.split(","))) if spec else t("options.keyboard.default")

    def km_rows(self):
        """(action, label, key shown) for each action, then the restore row."""
        if self.km_pad:
            m, rows = es_keymap.pad_parse(str(self.cfg.get("padmap", ""))), []
            for a in es_keymap.PAD_ACTIONS:
                rows.append((a, t("keymap.action." + a), m[a]))
            rows.append(("reset", t("options.controller.reset"), ""))
            return rows
        m = es_keymap.parse(str(self.cfg.get("keymap", "")))
        rows = []
        for a in es_keymap.SHOWN:
            lab = t("keymap.play." + a)          # what the key does in a song: menus have fixed keys
            rows.append((a, lab, t("options.keyboard.none") if m[a] == "none" else m[a]))
        rows.append(("reset", t("options.keyboard.reset"), ""))
        return rows

    def km_got(self, name) -> None:
        """The key pressed while the keymap screen waits for one (an SDL name, None when unknown)."""
        self.km_capture, self.dirty = False, True
        if name is None:
            self.message = t("options.keyboard.reserved")
            return
        act = self.km_rows()[self.sel["keymap"]][0]
        if self.km_pad:
            m = es_keymap.pad_parse(str(self.cfg.get("padmap", "")))
            if es_keymap.set_pad(m, act, name):
                self.cfg["padmap"] = es_keymap.pad_serialize(m)
                self.es_main.save_config(self.data, self.cfg)
            self.message = ""
            return
        m = es_keymap.parse(str(self.cfg.get("keymap", "")))
        if es_keymap.set_key(m, act, name) == es_keymap.OK:
            self.cfg["keymap"] = es_keymap.serialize(m)
            self.es_main.save_config(self.data, self.cfg)
            self.message = ""
        else:
            self.message = t("options.keyboard.reserved")

    def draw_key_map(self, img, top, sel_act):
        m, d = es_keymap.parse(str(self.cfg.get("keymap", ""))), th.SmoothDraw(img)
        for act, cap, x, row, hw in es_keymap.BOXES:
            y = top + row * 48
            d.rounded_rectangle((x - hw, y, x + hw, y + 26), 5, fill=th.MAGENTA if act == sel_act else (40, 40, 48), outline=th.DIM)
            for s, size, cy, col in ((cap, 13, y - 9, th.DIM), (es_keymap.box_name(m[act]), 17, y + 13, th.WHITE)):
                v = self.text(s, size, col)
                if v.width > 2 * hw - 6:
                    v = v.resize((2 * hw - 6, v.height))
                img.alpha_composite(v, (x - v.width // 2, cy - v.height // 2))

    def draw_keymap(self, img):
        self._title(img, "CONTROLLER" if self.km_pad else "KEYBOARD", "PAD " if self.km_pad else "KEY ", "MAP", th.MAGENTA)
        a = self.assets()
        rows = self.km_rows()
        sel = min(self.sel["keymap"], len(rows) - 1)
        vis, y0 = 7, 192
        if not self.km_pad:
            self.draw_key_map(img, 182, rows[sel][0])
            vis, y0 = 5, 282
        top = max(0, min(sel - vis // 2, len(rows) - vis))
        for j, (act, label, key) in enumerate(rows[top:top + vis]):
            i, y = top + j, y0 + j * 34
            if i == sel:
                img.alpha_composite(a["band"].resize((848, a["band"].height - 6)), (32, y - 14))
            col = th.WHITE if i == sel else th.DIM
            if self.km_pad and act in PSP_SYMBOLS:   # the PSP's own symbol, drawn: the Latin face has no ×○□△ or arrows
                draw_psp_symbol(th.SmoothDraw(img), act, 58, y + 1, 24, col)
            else:
                img.alpha_composite(self.text(label, 24, col), (56, y - 2))
            if key:
                shown = t("options.controller.press" if self.km_pad else "options.keyboard.press") if (self.km_capture and i == sel) else key
                v = self.text(shown, 24, th.LIME if i == sel else th.DIM)
                img.alpha_composite(v, (860 - v.width - 28, y - 2))
        hint = self.message or t("options.hint_controller" if self.km_pad else "options.hint_keyboard")
        for j, ln in enumerate(self.wrap(hint, 15, 860)[:3]):
            img.alpha_composite(self.text(ln, 15, th.DIM if not self.message else th.LIME), (56, 447 + j * 18))
        self._footer(img)

    def confirm_label(self) -> str:
        """The confirm row: "Circle confirms" in the PlayStation style, the letter of that button in the others."""
        v = self.cfg.get("confirm", "auto")
        if v == "auto" or self.button_style() in ("playstation", "keyboard"):
            return t("options.confirm." + v)
        return t("options.confirm.letter", btn=self.button_name(self.confirm_mode()))

    def confirm_hint(self) -> str:
        if self.button_style() in ("playstation", "keyboard"):
            return t("options.hint_confirm")
        return t("options.hint_confirm_letter", east=self.button_name("circle"), south=self.button_name("cross"))

    def texpack_label(self) -> str:
        import es_texpack
        if not es_texpack.platform_key():
            return t("options.texpack.na")
        if not es_texpack.pack_built(self.data) or es_texpack.needs_rebuild(self.data, self.cfg):
            return t("options.texpack.notbuilt", minutes=es_texpack.estimate_minutes(es_texpack_model(self.cfg)))
        state = t("options.texpack.on" if self.cfg.get("texpack") == "on" else "options.texpack.off")
        n = es_texpack.queue_count(self.data)
        if n:
            return t("options.texpack.new", state=state, count=n)
        c = es_texpack.convert_count(self.data)
        return t("options.texpack.convert", state=state, count=c) if c else state

    def _tab_bar(self, img, y=140):
        """The tab names with the shoulder/trigger symbols of the controller in use at both ends."""
        import es_buttons
        d = th.SmoothDraw(img)
        left, right = es_buttons.tab_pills(self.button_style())
        x = 32
        pill = lambda a, b: self.text(f"{a}/{b}" if b else a, 15, th.WHITE, kind="title", slant=0.0)  # noqa: E731
        for lab in (left,):
            im = pill(*lab)
            d.rounded_rectangle([x, y + 2, x + im.width + 14, y + 26], radius=6, fill=(16, 16, 16), outline=(90, 90, 90))
            img.alpha_composite(im, (x + 7, y + 14 - im.height // 2))
            x += im.width + 14 + 18
        keys = self.text("Q / E   Ctrl+Tab", 14, th.DIM)
        rp = pill(*right)
        room = W - 24 - keys.width - 8 - (x + rp.width + 6)   # for the names and their gaps
        for size, gap in ((20, 26), (19, 18), (17, 14), (15, 12)):
            if sum(self.text(t("options.tab." + n), size, th.WHITE).width + gap for n, _ in OPTION_TABS) <= room:
                break
        for i, (name, _) in enumerate(OPTION_TABS):
            cur = i == self.tab
            im = self.text(t("options.tab." + name), size, th.WHITE if cur else th.DIM)
            img.alpha_composite(im, (x, y + 2))
            if cur:
                d.rectangle([x, y + 28, x + im.width, y + 30], fill=th.LIME)
            x += im.width + gap
        im = rp
        d.rounded_rectangle([x - 8, y + 2, x + im.width + 6, y + 26], radius=6, fill=(16, 16, 16), outline=(90, 90, 90))
        img.alpha_composite(im, (x - 1, y + 14 - im.height // 2))
        img.alpha_composite(keys, (W - 24 - keys.width, y + 8))

    def draw_options(self, img):
        self._title(img, "OPTIONS", "GAME ", "OPTIONS", th.MAGENTA)
        self._tab_bar(img)
        a = self.assets()
        rows = self.options_rows()
        c_lang = self.cfg["language"] if self.cfg["language"] in es_i18n.LANGS else None
        y0 = 192
        step = min(34, 250 // len(rows))
        fs = 24 if step >= 30 else max(13, step - 4)
        for i, (key, label, val) in enumerate(rows):
            y = y0 + i * step
            if i == self.sel["options"]:
                band = a["band"].resize((848, a["band"].height - 6))
                img.alpha_composite(band, (32, y - 14))
            col = th.WHITE if i == self.sel["options"] else th.DIM
            img.alpha_composite(self.text(label, fs, col), (56, y - 2))
            if val:
                v = self.text(val, fs, th.LIME if i == self.sel["options"] else th.DIM,
                              lang=c_lang if key == "language" else None)
                img.alpha_composite(v, (860 - v.width - 28, y - 2))
                if i == self.sel["options"]:
                    d = th.SmoothDraw(img)
                    d.polygon([(860 - v.width - 52, y + 12), (860 - v.width - 40, y + 4), (860 - v.width - 40, y + 20)], fill=th.WHITE)
                    d.polygon([(870, y + 4), (870, y + 20), (882, y + 12)], fill=th.WHITE)
        key = rows[self.sel["options"]][0]
        hint = (t("options.hint_unlock") if key in ("unlock", "unlock_items")
                else self.confirm_hint() if key == "confirm"
                else t("options.hint_refresh") if key == "refresh"
                else t("options.hint_fever", fever_btn=self.button_name("cross")) if key == "fever"
                else t("options.hint_buttons") if key == "button_style"
                else t("options.hint_triggers") if key == "triggers_2t"
                else t("options.hint_audio_output") if key == "audio_output"
                else t("options.hint_keysounds") if key == "keysounds"
                else t("options.hint_audio_buf") if key == "audio_buf"
                else t("options.hint_score") if key == "score"
                else t("options.hint_speed") if key == "speed"
                else t("options.hint_startmode") if key == "start_mode"
                else t("options.hint_bga") if key == "bga_smooth"
                else t("options.hint_video_upscale") if key == "video_upscale"
                else t("options.hint_present") if key == "present_filter"
                else t("options.hint_aa") if key == "aa"
                else t("options.hint_tex_upscale") if key == "tex_upscale"
                else t("options.hint_high_fps") if key == "high_fps"
                else t("options.hint_high_fps_effects") if key == "high_fps_effects"
                else t("options.hint_vrr") if key == "vrr"
                else t("options.hint_calibrate") if key == "calibrate"
                else t("options.hint_audio_offset") if key == "audio_offset"
                else t("options.hint_video_offset") if key == "video_offset"
                else t("options.hint_texpack", size=self._tp().download_size_mb(es_texpack_model(self.cfg)),
                       minutes=self._tp().estimate_minutes(es_texpack_model(self.cfg))) if key == "texpack"
                else t("options.hint_texpack_model") if key == "texpack_model"
                else t("options.hint_texpack_auto") if key == "texpack_auto"
                else t("options.hint_app_update") if key == "app_update_check"
                else t("options.hint_save"))
        # three lines of 15 px fit between the last row and the footer (the hints of Fever, Scoring and Speed
        # end with "in MISSION the Original rules apply")
        for j, ln in enumerate(self.wrap(hint, 15, 860)[:3]):
            img.alpha_composite(self.text(ln, 15, th.DIM), (56, 447 + j * 18))
        self._footer(img)

    def invite_wanted(self) -> bool:
        """After the preparation: offer the AI texture pack when it can be made and is not."""
        import es_texpack
        return bool(es_texpack.platform_key()) and not es_texpack.pack_built(self.data) and es_texpack.vulkan_present()

    def draw_invite(self, img):
        self._title(img, "TEXTURES", "HI-RES ", "AI", th.MAGENTA)
        tp = self._tp()
        m = es_texpack_model(self.cfg)
        body = t("invite.body", minutes=tp.estimate_minutes(m), size=tp.download_size_mb(m))
        lines = [(ln, th.WHITE) for ln in self.wrap(body, 19, 800)]
        lines += [(ln, th.DIM) for ln in self.wrap(t("invite.note"), 16, 800)]
        self._panel(img, 56, 168, 848, 24 + len(lines) * 28, lines)
        self._items(img, [(t("invite.now"), True), (t("invite.later"), True)], self.sel["invite"], y0=392, step=52)
        self._footer(img)

    def after_offers(self, screen: str) -> None:
        """The texture offer is over: the calibration offer of a new preparation (once ever), else `screen`."""
        if self.calib_next is not None and not self.cfg.get("calib_prompted"):
            self.calib_next, self.sel["calib_prompt"] = screen, 0
            self.goto("calib_prompt")
        else:
            self.calib_next = None
            self.goto(screen)

    def draw_calib_prompt(self, img):
        self._title(img, "CALIBRATE", "AUDIO & ", "VIDEO", th.MAGENTA)
        lines = [(ln, th.WHITE) for ln in self.wrap(t("calibprompt.body"), 19, 800)]
        self._panel(img, 56, 168, 848, 24 + len(lines) * 28, lines)
        self._items(img, [(t("calibprompt.now"), True), (t("calibprompt.later"), True)], self.sel["calib_prompt"], y0=392, step=52)
        self._footer(img)

    def draw_texpack(self, img):
        self._title(img, "TEXTURES", "HI-RES ", "AI", th.MAGENTA)
        tp = self._tp()
        if self.tp_state == "confirm":
            body = ((t("texpack.body_queue", count=tp.queue_count(self.data)) if tp.queue_count(self.data)
                     else t("texpack.body_convert", count=tp.convert_count(self.data))) if self.tp_mode == "queue"
                    else t("texpack.body" if es_texpack_model(self.cfg) == "dat2" else "texpack.body_avideo4",
                           size=tp.download_size_mb(es_texpack_model(self.cfg)),
                           minutes=tp.estimate_minutes(es_texpack_model(self.cfg))))
            if not tp.uses_gpu(es_texpack_model(self.cfg)):
                body += " " + t("texpack.cpu_warn")
                if tp.cuda_hint():
                    body += " " + t("texpack.cuda_hint")

            lines = [(ln, th.WHITE) for ln in self.wrap(body, 19, 800)]
            lines += [(ln, th.DIM) for ln in self.wrap(t("texpack.credits"), 16, 800)]
            self._panel(img, 56, 168, 848, 24 + len(lines) * 28, lines, size=19)
            self._items(img, [(t("texpack.start"), True)], 0, y0=400)
            self._footer(img, move=False)
        else:
            step = t("texpack.step." + self.step) if self.tp_state == "working" and self.step else ""
            x0, x1, y = 56, 904, 330
            d = th.SmoothDraw(img)
            d.rectangle([x0, y, x1, y + 6], fill=(30, 36, 40, 255))
            fx = x0 + int((x1 - x0) * self.progress)
            if fx > x0:
                img.alpha_composite(th.hgradient(fx - x0, 6, [(0, th.GREEN + (255,)), (1, th.CYAN + (255,))]), (x0, y))
            img.alpha_composite(self.text(step or "", 32, th.WHITE), (56, 270))
            msg = self.tp_text
            lines = [(ln, th.LIME if self.tp_state == "done" else (255, 110, 110))
                     for ln in self.wrap(msg, 19, 800)]
            if lines:
                self._panel(img, 56, 372, 848, 24 + len(lines) * 28, lines)
            self._footer(img, ok=self.tp_state in ("done", "failed"), back=True, move=False)

    def _tp(self):
        import es_texpack
        return es_texpack

    # -- transitions ----------------------------------------------------------

    def goto(self, screen: str):
        self.prev_img = self.compose()
        self.screen = screen
        if screen == "play":
            self.setup_back = False
        self.trans_t0 = time.monotonic()
        self.message = "" if screen not in ("loading",) else self.message
        self.dirty = True

    def frame(self) -> Image.Image:
        img = self.compose()
        if self.prev_img is not None:
            tt = (time.monotonic() - self.trans_t0) / 0.22
            if tt >= 1:
                self.prev_img = None
            else:
                e = 1 - (1 - tt) ** 3
                out = self.prev_img.copy()
                moved = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                moved.alpha_composite(img, (int((1 - e) * 70), 0))
                moved.putalpha(moved.getchannel("A").point(lambda v: int(v * e)))
                out.alpha_composite(moved)
                self.dirty = True
                return out
        return img

    # -- input ----------------------------------------------------------------

    def key(self, k: str, host) -> None:
        """k in up/down/left/right/ok/back; host provides ask_iso/ask_dir/launch/quit."""
        s = self.screen
        self.dirty = True
        if s == "setup":
            n = 3
            if k == "up":
                self.sel[s] = (self.sel[s] - 1) % n
            elif k == "down":
                self.sel[s] = (self.sel[s] + 1) % n
            elif k == "back" and self.setup_back:
                self.goto("play")
            elif k == "ok":
                self.message = ""
                if self.sel[s] == 0:
                    p = host.ask_iso()
                    if p:
                        self.set_iso(Path(p))
                elif self.sel[s] == 1:
                    p = host.ask_dir() if self.setup_update_ok() else None
                    if p:
                        self.set_setup_update(Path(p))
                elif self.sel[s] == 2 and self.iso_status[0] == "ok":
                    host.start_prepare(self.iso)
                elif self.sel[s] == 2 and self.es_prepare_ready():
                    self.goto("play")
        elif s == "loading":
            if k == "back":
                self.cancel_flag = True
        elif s == "keymap":
            rows = self.km_rows()
            if self.km_capture:
                if k == "back":
                    self.km_capture = False
            elif k == "back":
                self.goto("options")
            elif k in ("up", "down"):
                self.sel[s] = (self.sel[s] + (1 if k == "down" else -1)) % len(rows)
                self.message = ""
            elif k == "ok":
                if rows[self.sel[s]][0] == "reset":
                    self.cfg["padmap" if self.km_pad else "keymap"] = ""
                    self.es_main.save_config(self.data, self.cfg)
                    self.message = ""
                else:
                    self.km_capture, self.message = True, ""
        elif s == "texpack":
            if self.tp_state == "confirm":
                if k == "back":
                    self.goto("options")
                elif k == "ok":
                    self.tp_state, self.tp_text = "working", ""
                    self.progress, self.step, self.cancel_flag = 0.0, "tools", False
                    host.start_texpack()
            elif self.tp_state == "working":
                if k == "back":
                    self.cancel_flag = True
            elif k in ("ok", "back"):
                self.after_offers("options")
        elif s == "play":
            rows = [r for r, _ in self.play_items()]
            self.sel[s] = min(self.sel[s], len(rows) - 1)
            cur = rows[self.sel[s]]
            if k == "up":
                self.sel[s] = (self.sel[s] - 1) % len(rows)
            elif k == "down":
                self.sel[s] = (self.sel[s] + 1) % len(rows)
            elif cur == "edition" and k in ("left", "right", "ok"):
                self.cycle_edition(-1 if k == "left" else 1)
            elif k == "ok":
                if cur == "play":
                    host.launch()
                elif cur == "options":
                    self.goto("options")
                elif cur == "au_open":
                    self.sel["appupdate"] = 0
                    self.goto("appupdate")
                elif cur == "manage":
                    self.sel["manage"] = 0
                    self.goto("manage")
                else:
                    host.quit()
        elif s == "manage":
            rows = [r for r, _ in self.manage_items()]
            self.sel[s] = min(self.sel[s], len(rows) - 1)
            cur = rows[self.sel[s]]
            if k in ("up", "down"):
                self.sel[s] = (self.sel[s] + (1 if k == "down" else -1)) % len(rows)
            elif k == "back":
                self.goto("play")
            elif k == "ok":
                self.message = ""
                if cur == "other_disc":
                    self.iso, self.iso_status, self.upd_edition, self.upd_src, self.upd_text = None, ("", ""), None, None, ""
                    self.sel["setup"], self.setup_back = 0, True
                    self.goto("setup")
                elif cur == "update":
                    p = host.ask_dir()
                    if p and self.set_update(Path(p)):
                        host.start_prepare(None)
                elif cur == "save":
                    disc = es_edition.EDITIONS[self.edition].disc_id
                    try:
                        self.message = t("main.backup_done", path=self.es_main.backup_save(self.edata(), disc))
                    except OSError as e:
                        self.message = t("main.backup_failed", error=str(e)) if self.save_of().exists() else t("main.backup_none")
                elif cur == "import_save":
                    self.import_save(host)
                elif cur == "open_save":
                    try:
                        open_folder(self.save_of().parent)
                    except OSError as e:
                        self.message = t("main.open_failed", error=str(e))
        elif s == "appupdate":
            rows = [r for r, _ in self.au_rows()]
            self.sel[s] = min(self.sel[s], len(rows) - 1)
            if k in ("up", "down"):
                self.sel[s] = (self.sel[s] + (1 if k == "down" else -1)) % len(rows)
            elif k == "back" or (k == "ok" and rows[self.sel[s]] == "au_later"):
                self.au_later = True
                self.goto("play")
            elif k == "ok" and rows[self.sel[s]] == "au_update":
                host.start_app_update()
            elif k == "ok":                                   # au_skip
                au = self.app_update_offer()
                self.cfg["app_update_skipped"] = au["version"] if au else ""
                self.es_main.save_config(self.data, self.cfg)
                self.goto("play")
        elif s == "invite":
            if k in ("up", "down"):
                self.sel[s] = 1 - self.sel[s]
            elif k == "ok" and self.sel[s] == 0:
                self.tab, self.sel["options"] = 1, 0
                self.tp_state, self.tp_text, self.tp_mode = "working", "", "build"
                self.progress, self.step, self.cancel_flag = 0.0, "tools", False
                self.goto("texpack")
                host.start_texpack()
            elif k in ("ok", "back"):                # later: the Textures tab has the button
                self.tab, self.sel["options"] = 1, 0
                self.after_offers("options")
        elif s == "calib_prompt":
            if k in ("up", "down"):
                self.sel[s] = 1 - self.sel[s]
            elif k in ("ok", "back"):
                screen, self.calib_next = self.calib_next or "play", None
                self.cfg["calib_prompted"] = True           # now or later: not asked again
                self.es_main.save_config(self.data, self.cfg)
                self.goto(screen)
                if k == "ok" and self.sel[s] == 0:
                    host.launch(("--calibrate",))
        elif s == "options":
            if k in ("tab_prev", "tab_next"):
                self.tab = (self.tab + (1 if k == "tab_next" else -1)) % len(OPTION_TABS)
                self.sel[s] = 0
                return
            rows = self.options_rows()
            if k == "back":
                self.goto("play")
            elif k == "up":
                self.sel[s] = (self.sel[s] - 1) % len(rows)
            elif k == "down":
                self.sel[s] = (self.sel[s] + 1) % len(rows)
            elif k in ("left", "right", "ok"):
                if rows[self.sel[s]][0] != "calibrate":
                    self.change(rows[self.sel[s]][0], -1 if k == "left" else 1, host)
                elif k == "ok":                  # the calibration is the game's own: it opens there on the title
                    host.launch(("--calibrate",))

    def change(self, key: str, d: int, host):
        c = self.cfg
        cyc = lambda lst, cur: lst[(lst.index(cur) + d) % len(lst)] if cur in lst else lst[0]  # noqa: E731
        if key == "language":
            c["language"] = cyc(["auto"] + es_i18n.LANGS, c["language"])
            es_i18n.set_language(c["language"])
            self.text_cache.clear()
            host.set_confirm(self.confirm_mode())
        elif key == "scale":
            c["scale"] = cyc(SCALES, str(c["scale"]))
        elif key in ("unlock", "unlock_items"):
            c[key] = not c[key]
        elif key in ("audio_offset", "video_offset"):
            lo, hi = self.es_main.OFFSET_RANGES[key]
            v = self.es_main.offset_value(key, c.get(key, 0))
            v = (v // 5 + 1) * 5 if d > 0 else (v - 1) // 5 * 5    # next multiple of 5: a calibrated 57 can reach 0
            c[key] = max(lo, min(hi, v))
        elif key == "key_trim":
            c["key_trim"] = cyc(KEY_TRIMS, str(c["key_trim"]))
        elif key in ("keymap", "padmap"):
            self.km_pad = key == "padmap"
            self.sel["keymap"], self.km_capture, self.message = 0, False, ""
            self.goto("keymap")
            return
        elif key == "texpack":
            import es_texpack
            self.message = ""
            if not es_texpack.platform_key():
                self.message = t("texpack.unsupported", arch=es_texpack.arch_name())
            elif not es_texpack.pack_built(self.data) or es_texpack.needs_rebuild(self.data, c) \
                    or es_texpack.queue_count(self.data) or es_texpack.convert_count(self.data):
                rebuild = not es_texpack.pack_built(self.data) or es_texpack.needs_rebuild(self.data, c)
                if not self.es_prepare_ready():
                    self.message = t("texpack.not_ready")
                elif rebuild and not es_texpack.vulkan_present():
                    self.message = t("texpack.no_vulkan")
                else:
                    self.tp_state, self.tp_text = "confirm", ""
                    self.tp_mode = "build" if rebuild else "queue"
                    self.goto("texpack")
                    return
            else:
                c["texpack"] = "off" if c.get("texpack") == "on" else "on"
        elif key == "texpack_model":
            c[key] = cyc(list(self.es_main.TEXPACK_MODEL_VALUES), es_texpack_model(c))
        elif key == "confirm":
            c["confirm"] = cyc(list(self.es_main.CONFIRM_VALUES), c.get("confirm", "auto"))
            host.set_confirm(self.confirm_mode())
        elif key == "refresh":
            c["refresh"] = cyc(list(self.es_main.REFRESH_VALUES), str(c.get("refresh", "native")))
        elif key == "fever":
            c["fever"] = cyc(list(self.es_main.FEVER_VALUES), str(c.get("fever", "respect")))
        elif key == "score":
            c["score"] = cyc(list(self.es_main.SCORE_VALUES), str(c.get("score", "respect")))
        elif key == "speed":
            c["speed"] = cyc(list(self.es_main.SPEED_VALUES), str(c.get("speed", "respect")))
        elif key == "button_style":
            c["button_style"] = cyc(list(self.es_main.BUTTON_STYLE_VALUES), str(c.get("button_style", "auto")))
            host.set_confirm(self.confirm_mode())
        elif key in ("app_update_check", "texpack_auto"):
            c[key] = cyc(list(self.es_main.APP_UPDATE_VALUES), str(c.get(key, "on")))
        elif key == "keysounds":
            c[key] = cyc(list(self.es_main.KEYSOUNDS_VALUES), str(c.get(key, "buttons")))
        elif key == "audio_output":
            c[key] = cyc(list(self.es_main.AUDIO_OUTPUT_VALUES), str(c.get(key, "stereo")))
        elif key == "audio_buf":
            c[key] = cyc(list(self.es_main.AUDIO_BUF_VALUES), str(c.get(key, "auto")))
        elif key == "triggers_2t":
            c["triggers_2t"] = cyc(list(self.es_main.TRIGGERS_2T_VALUES), str(c.get("triggers_2t", "stick")))
        elif key == "start_mode":
            c["start_mode"] = cyc(list(self.es_main.START_MODE_VALUES), str(c.get("start_mode", "last")))
        elif key == "present_filter":
            c[key] = cyc(list(self.es_main.PRESENT_FILTER_VALUES), str(c.get(key, "sharp")))
        elif key == "aa":
            c[key] = cyc(list(self.es_main.AA_VALUES), str(c.get(key, "off")))
        elif key == "tex_upscale":
            c[key] = cyc(list(self.es_main.TEX_UPSCALE_VALUES), str(c.get(key, "off")))
        elif key == "high_fps":
            c[key] = cyc(list(self.es_main.HIGH_FPS_MODES), str(c.get(key, "auto")))
        elif key == "high_fps_effects":
            c[key] = cyc(list(self.es_main.HIGH_FPS_VALUES), str(c.get(key, "on")))
        elif key == "vrr":
            c[key] = cyc(list(self.es_main.VRR_VALUES), str(c.get(key, "auto")))
        elif key == "video_upscale":
            c["video_upscale"] = "off" if str(c.get("video_upscale", "on")) == "on" else "on"
        elif key == "bga_smooth":
            c["bga_smooth"] = cyc(list(self.es_main.BGA_VALUES), str(c.get("bga_smooth", "0")))
        elif key == "renderer":
            c["renderer"] = cyc(RENDERERS, c["renderer"])
        elif key == "restore":
            keep = {k: v for k, v in c.items() if k in ("language", "app_update_last", "app_update_info", "app_update_skipped", "app_update_shown", "calib_prompted")}
            c.update(self.es_main.CONFIG_DEFAULTS)
            c.update(keep)
            host.set_confirm(self.confirm_mode())
        self.es_main.save_config(self.data, c)

    def set_iso(self, p: Path):
        from es_chd import ChdError
        from es_cso import CsoError
        from es_pipeline import Iso9660, PipelineError, parse_sfo
        self.iso = p
        self.upd_edition = self.upd_src = None      # an update chosen for the previous image no longer applies
        self.upd_text = ""
        self.iso_edition = es_edition.DEFAULT
        self.dirty = True        # the dialog's own redraws cleared it: the result must be drawn on return
        try:
            iso = Iso9660(p)
            try:
                entries = {e.path: e for e in iso.walk()}
                sfo_e = entries.get("PSP_GAME/PARAM.SFO")
                if not sfo_e or "PSP_GAME/SYSDIR/EBOOT.BIN" not in entries:
                    self.iso_status = ("err", t("welcome.not_psp"))
                    return
                sfo = parse_sfo(iso.read_file(sfo_e))
            finally:
                iso.close()
        except (OSError, PipelineError, struct_error) as e:
            msg = str(e)
            if isinstance(e, (ChdError, CsoError)):      # already a full, translated sentence
                self.iso_status = ("err", msg)
            else:
                self.iso_status = ("err", t("welcome.not_psp") if "ISO9660" in msg else t("welcome.unreadable", error=msg))
            return
        did, title = sfo.get("DISC_ID", "?"), sfo.get("TITLE", "?")
        if did not in es_edition.DISC_IDS:
            self.iso_status = ("err", t("welcome.wrong_region", title=title, id=did))
        elif es_edition.identify(sfo) is None or not es_edition.identify(sfo).supported:
            try:
                es_edition.require_supported(sfo)
            except es_edition.EditionError as e:
                self.iso_status = ("err", str(e))
        else:
            self.iso_status = ("ok", t("welcome.ok", title=title, id=did) + "  -  " + p.name)
            self.iso_edition = es_edition.identify(sfo).key
            self.sel["setup"] = 2

    def prepare_stages(self, iso: Optional[Path]) -> list:
        """(edition, image, update PBOOT) in the order they are prepared: an update alone, or the image's base and then
        the update chosen with it (one progress bar, the current edition ends as the update's)."""
        if iso is None and self.rebuild:            # round 58: the editions to rebuild, the one played last first
            return [(k, None, None) for k in self.rebuild]
        if iso is None and self.upd_edition:        # an update on an already prepared base
            return [(self.upd_edition, None, self.upd_src)]
        stages = [(self.iso_edition if iso else self.edition, iso, None)]
        if iso and self.upd_edition:
            stages.append((self.upd_edition, None, self.upd_src))
        return stages

    def update_of(self, base: str) -> Optional[es_edition.Edition]:
        return next((e for e in es_edition.EDITIONS.values() if e.base == base), None)

    def setup_update_ok(self) -> bool:
        """The setup screen's update row is usable: a valid image of an edition that has an update."""
        return self.iso_status[0] == "ok" and self.update_of(self.iso_edition) is not None

    def set_setup_update(self, p: Path) -> bool:
        """An update chosen on the setup screen, after the image: it must be this edition's. It is prepared right after the base."""
        from es_pipeline import PipelineError
        try:
            pb = self.es_prepare.find_pboot(p)
            e = self.es_prepare.update_edition(pb)
            if e.base != self.iso_edition:
                raise PipelineError(t("update.wrong_edition", update=e.key, edition=self.iso_edition))
        except PipelineError as ex:
            self.message = str(ex)
            return False
        self.upd_edition, self.upd_src = e.key, pb
        self.upd_text = t("update.recognized", version=e.app_ver.lstrip("0"))
        return True


import struct  # noqa: E402
struct_error = struct.error


def to_photo(tk, img: Image.Image):
    """An image with alpha (the window icon) as a Tk photo: PNG, base64."""
    buf = io.BytesIO()
    img.save(buf, "PNG", compress_level=1)
    return tk.PhotoImage(data=base64.b64encode(buf.getvalue()))


def frame_photo(tk, img: Image.Image, photo=None):
    """An opaque frame as a Tk photo through raw PPM: no PNG encode, no base64 (about 8x
    faster, ~3 ms for 960x540). With `photo`, that image is updated in place."""
    rgb = img.convert("RGB")
    data = b"P6 %d %d 255\n" % rgb.size + rgb.tobytes()
    if photo is None:
        return tk.PhotoImage(data=data, format="PPM")
    photo.configure(data=data, format="PPM")
    return photo


class App:
    def __init__(self, ui: Ui):
        import tkinter as tk
        from tkinter import filedialog
        self.tk, self.fd = tk, filedialog
        self.ui = ui
        self.root = tk.Tk()
        self.root.title(t("app.title"))
        self.root.resizable(False, False)
        try:                                   # the application icon (es_icon)
            import es_icon
            self.icon_photo = to_photo(tk, es_icon.render(128))
            self.root.iconphoto(True, self.icon_photo)
        except Exception:                      # noqa: BLE001  a missing icon must not stop the launcher
            pass
        self.canvas = tk.Canvas(self.root, width=W, height=H, highlightthickness=0, bg="black")
        self.canvas.pack()
        self.item = self.canvas.create_image(0, 0, anchor="nw")
        self.photo = None
        self.q: queue.Queue = queue.Queue()
        self.thread: Optional[threading.Thread] = None
        self.modal = 0                         # >0 while a dialog is open: the pad must not drive the screen behind
        self._anim = False                     # a frame is already scheduled for the running transition
        names = {"Up": "up", "Down": "down", "Left": "left", "Right": "right", "Return": "ok",
                 "KP_Enter": "ok", "space": "ok", "Escape": "back", "BackSpace": "back"}
        for ks, nm in names.items():
            self.root.bind(f"<{ks}>", lambda e, nm=nm: self.press(nm, e))
        for ks, nm in (("q", "tab_prev"), ("Q", "tab_prev"), ("e", "tab_next"), ("E", "tab_next"),
                       ("Control-Tab", "tab_next"), ("Control-Shift-Tab", "tab_prev"),
                       ("Control-ISO_Left_Tab", "tab_prev")):
            self.root.bind(f"<{ks}>", lambda e, nm=nm: self.press(nm, e))
        self.root.bind("<Key>", lambda e: self.press("", e))      # any other key: only the keymap screen waiting for one wants it
        self.root.protocol("WM_DELETE_WINDOW", self.quit)
        import es_pad
        self.pad = es_pad.Pad(ui.kit)
        self.pad_held = None
        self.set_confirm(ui.confirm_mode())
        self.auto_started = False
        if ui.es_prepare_ready():
            ui.screen = "play"
            note = ui.es_main.update_notice(ui.data, ui.cfg)      # the old 1.02 mix: say it once, on the launcher
            ui.message = note or ""
            news = es_appupdate.opens_launcher(ui.cfg, ui.program_version())     # a new version known from an earlier check: say it once
            if news:
                ui.cfg["app_update_shown"] = es_appupdate.pending(ui.cfg, ui.program_version())["version"]
                ui.es_main.save_config(ui.data, ui.cfg)
                if not note:
                    ui.screen = "appupdate"
            if ui.es_main.startup_action(True, back_to_launcher=bool(note), app_update=news) == "game":      # ready: open the game itself (round 50)
                self.root.after(0, self.launch_auto)
        else:
            try:
                src = ui.discover_sources()
            except Exception:                  # noqa: BLE001  looking around must never stop the launcher
                src = None
            if src in ("data", "rebuild"):     # the disc is already extracted here: no image, no extraction
                self.root.after(50, lambda: self.start_prepare(None))
        self.after_update_start()
        self.tick()
        if self.pad.available:
            self.pad_tick()

    def after_update_start(self):
        """Round 52: delete what the last update left behind, then look for a new version in a thread (silent on any error)."""
        ui = self.ui
        own = Path(os.environ["APPIMAGE"]).name if os.environ.get("APPIMAGE") else None
        try:
            es_appupdate.cleanup_old(es_portable_app_dir(), own)
        except Exception:                      # noqa: BLE001
            pass
        if not es_appupdate.enabled(ui.cfg) or not es_appupdate.package_suffix() and not os.environ.get(es_appupdate.API_ENV):
            return
        cfg, cur = dict(ui.cfg), ui.program_version()

        def work():
            info = es_appupdate.check(cfg, cur, log=lambda s: print(s, file=sys.stderr))
            self.q.put(("au_info", (cfg.get("app_update_last"), cfg.get("app_update_info"), info)))
        threading.Thread(target=work, daemon=True).start()

    def start_app_update(self):
        """The player's click: download (progress, cancel on Back), check the sha256, swap the files, start the new program."""
        ui = self.ui
        info = es_appupdate.pending(ui.cfg, ui.program_version())
        if not info or not es_appupdate.can_apply() or not info.get("url"):
            return
        ui.progress, ui.step, ui.message, ui.cancel_flag = 0.0, "appupdate", "", False
        ui.goto("loading")
        appdir = es_portable_app_dir()
        appimage = os.environ.get("APPIMAGE")

        import es_texpack

        def work():
            try:
                self.q.put(("au_done", es_appupdate.apply(info, appdir, appimage, lambda f: self.q.put(("p", f)), lambda: ui.cancel_flag)))
            except es_texpack.Cancelled:
                self.q.put(("au_fail", t("appupdate.cancelled")))
            except Exception as e:             # noqa: BLE001
                self.q.put(("au_fail", t("appupdate.failed", error=str(e))))
        self.thread = threading.Thread(target=work, daemon=True)
        self.thread.start()

    def press(self, k: str, ev=None):
        """A key (keyboard or pad): act now and redraw at once (idle callbacks coalesce a burst
        into one frame), not at the next timer tick."""
        if ev is not None and self.ui.screen == "keymap" and self.ui.km_capture and not self.ui.km_pad:
            if ev.keysym == "Escape":
                self.ui.km_capture = False
            else:
                self.ui.km_got(es_keymap.from_tk(ev.keysym, ev.char, ev.keycode))
            self.ui.dirty = True
            self.root.after_idle(self.redraw)
            return
        if not k:
            return
        self.ui.key(k, self)
        self.ui.dirty = True       # a system dialog inside key() may have redrawn (and cleared it) meanwhile
        self.root.after_idle(self.redraw)

    def redraw(self):
        ui = self.ui
        if not ui.dirty:
            return
        ui.dirty = False
        t0 = time.perf_counter()
        self.photo = frame_photo(self.tk, ui.frame(), self.photo)
        self.canvas.itemconfig(self.item, image=self.photo)
        self.root.title(t("app.title"))
        if ui.prev_img is not None and not self._anim:
            # A transition is running: the next frame is due one 60 Hz period after this one
            # started (not 16 ms after it ended, which made it ~30 ms a frame).
            self._anim = True
            self.root.after(max(1, 16 - int((time.perf_counter() - t0) * 1000)), self._next_anim)

    def _next_anim(self):
        self._anim = False
        self.redraw()

    def set_confirm(self, mode: str):
        """The pad's south/east buttons follow the confirm setting; so does the footer."""
        self.pad.confirm_cross = mode == "cross"
        self.ui.dirty = True

    def pad_tick(self):
        keys = self.pad.poll()
        if self.ui.screen == "keymap" and self.ui.km_pad and self.ui.km_capture:
            down = self.pad.down()                  # the raw buttons: the first one newly pressed is the answer
            if self.pad_held is not None and down - self.pad_held:
                self.ui.km_got(sorted(down - self.pad_held)[0])
                self.pad.rearm()
                self.redraw()
            self.pad_held, keys = down, []
        else:
            self.pad_held = None
        if self.pad.kind != self.ui.pad_style:         # `auto` button style follows the last controller used
            self.ui.pad_style = self.pad.kind
            self.ui.dirty = True
        # While the game runs the pad belongs to it: the same presses must not
        # also drive (and re-launch from) the hidden launcher.
        if not self.ui.running and not self.modal:
            for k in keys:
                self.press(k)
        self.root.after(PAD_POLL_MS, self.pad_tick)

    def bring_back(self):
        """The game ended (its exit confirmation, or the window closed): show the
        launcher again in front, focused, so a pad can drive it at once."""
        try:
            self.root.deiconify()
            self.root.lift()
            self.root.attributes("-topmost", True)
            self.root.after(300, lambda: self.root.attributes("-topmost", False))
            self.root.focus_force()
        except Exception:                      # noqa: BLE001
            pass

    def _modal(self, fn):
        """A blocking system dialog: the pad is mute while it is open (the launcher timers
        keep running under it), and what is held when it closes must be released first."""
        self.modal += 1
        try:
            return fn()
        finally:
            self.modal -= 1
            self.pad.rearm()

    def ask_iso(self):
        return self._modal(lambda: self.fd.askopenfilename(
            title=t("welcome.browse"), filetypes=[("ISO / CHD / CSO", "*.iso *.ISO *.chd *.CHD *.cso *.CSO"), ("*", "*")]))

    def ask_dir(self):
        return self._modal(lambda: self.fd.askopenfilename(
            title=t("welcome.update_dialog"), filetypes=[("PBOOT.PBP", "*.PBP *.pbp"), ("*", "*")]))

    def ask_save(self, dirs):
        kw = {"initialdir": str(dirs[0])} if dirs else {}
        return self._modal(lambda: self.fd.askopenfilename(
            title=t("main.import_save"), filetypes=[("SD.BIN", "SD.BIN SD.BIN.psp"), ("*", "*")], **kw))

    def confirm(self, text):
        from tkinter import messagebox
        return self._modal(lambda: messagebox.askokcancel(t("main.import_save"), text, default="cancel"))

    @property
    def running(self):
        return self.ui.running

    def quit(self):
        if self.ui.running and self.ui.running.poll() is None:
            self.ui.running.terminate()
        self.root.destroy()

    def start_prepare(self, iso: Optional[Path]):
        ui = self.ui
        ui.progress, ui.step, ui.message, ui.cancel_flag = 0.0, "verify", "", False
        stages = ui.prepare_stages(iso)
        ui.prep_edition = ui.rebuild[0] if ui.rebuild and iso is None else stages[-1][0]
        ui.goto("loading")
        n = len(stages)

        def prepper(i, ed, img, upd):
            return ui.es_prepare.Preparer(
                ui.es_prepare.PrepareOptions(iso=img, data_dir=es_edition.edition_dir(ui.data, ed), kit_dir=ui.kit, jobs=ui.jobs,
                                             edition=ed, update_src=upd, root=ui.data),
                log=lambda s: None,
                progress=lambda f, s: self.q.put(("p", (i + f) / n)),
                step=lambda s: self.q.put(("s", s)),
                cancelled=lambda: ui.cancel_flag)
        preps = [prepper(i, *st) for i, st in enumerate(stages)]

        def work():
            try:
                for pr in preps:
                    pr.run()
                self.q.put(("done", None))
            except Exception as e:                 # noqa: BLE001
                self.q.put(("fail", str(e)))
        self.thread = threading.Thread(target=work, daemon=True)
        self.thread.start()

    def start_texpack(self):
        ui = self.ui
        import es_texpack
        prep = ui.es_prepare.Preparer(ui.es_prepare.PrepareOptions(iso=Path("."), data_dir=ui.edata(), kit_dir=ui.kit,
                                                                     edition=ui.edition, root=ui.data))
        job = es_texpack.Job(ui.data, prep.game_exe(), ui.cfg, edition=ui.edition,
                             progress=lambda f: self.q.put(("tp", f)), step=lambda s: self.q.put(("ts", s)),
                             cancelled=lambda: ui.cancel_flag)

        def work():
            try:
                self.q.put(("tdone", job.run_queue() if ui.tp_mode == "queue" else job.run()))
            except es_texpack.Cancelled:
                self.q.put(("tfail", t("texpack.cancelled")))
            except es_texpack.TexPackError as e:
                msg = str(e)
                self.q.put(("tfail", t("texpack.no_net", error=msg) if "http" in msg.lower() else t("texpack.failed", error=msg)))
            except Exception as e:                 # noqa: BLE001
                self.q.put(("tfail", t("texpack.failed", error=str(e))))
        self.thread = threading.Thread(target=work, daemon=True)
        self.thread.start()

    def launch_auto(self):
        self.auto_started = True
        self.launch()
        if not self.ui.running:                # it did not start (not prepared after all): the launcher as before
            self.auto_started = False

    def launch(self, extra=()):
        ui = self.ui
        prep = ui.es_prepare.Preparer(ui.es_prepare.PrepareOptions(iso=Path("."), data_dir=ui.edata(), kit_dir=ui.kit,
                                                                     edition=ui.edition, root=ui.data))
        if not prep.is_prepared():
            ui.message = t("main.game_missing")
            return
        ui.es_main.remember_edition(ui.data, ui.cfg, ui.edition)
        cmd, env = ui.es_main.game_command(prep.game_exe(), ui.data, ui.cfg, extra, edition=ui.edition)
        env["EMOTIONALSENSE_LAUNCHER_BACK"] = "1"      # the game's options dialog offers "Restart the game" (76) and "Open the launcher" (75)
        self.crashes_before = set(ui.es_main.crash_reports(ui.data))
        self.game_started = time.time()
        ui.running = ui.es_main.spawn_game(cmd, env, ui.data, cfg=ui.cfg)
        ui.message = ""
        # Out of the way while the game runs (it may be full screen); tick() brings
        # the launcher back, focused, when the game process ends.
        try:
            self.root.withdraw()
        except Exception:                      # noqa: BLE001
            pass

    def tick(self):
        ui = self.ui
        try:
            while True:
                kind, v = self.q.get_nowait()
                if kind == "p":
                    ui.progress = v
                elif kind == "s":
                    ui.step = v
                elif kind == "tp":
                    ui.progress = v
                elif kind == "ts":
                    ui.step = v
                elif kind == "tdone":
                    ui.cfg["texpack"] = "on"
                    ui.es_main.save_config(ui.data, ui.cfg)
                    ui.tp_state, ui.tp_text = "done", t("texpack.done", count=v)
                elif kind == "tfail":
                    ui.tp_state, ui.tp_text = "failed", v
                elif kind == "done":
                    ui.message = ""
                    ui.calib_next = "play"
                    if ui.invite_wanted():
                        ui.goto("invite")
                    else:
                        ui.after_offers("play")
                    ui.finish_prepare()          # after goto, which clears the message
                elif kind == "au_info":
                    last, cached, info = v
                    ui.es_main.reload_config(ui.data, ui.cfg)
                    ui.cfg.update(app_update_last=last, app_update_info=cached)
                    ui.es_main.save_config(ui.data, ui.cfg)
                elif kind == "au_done":
                    es_appupdate.restart(v)
                    self.quit()
                    return
                elif kind == "au_fail":
                    ui.goto("play")
                    ui.message = v
                elif kind == "fail":
                    cancelled = ui.cancel_flag
                    ui.message = t("prepare.cancelled") if cancelled else t("prepare.failed", error=v)
                    ui.rebuild = []
                    ui.goto("setup")
                    ui.iso_status = ("err" if not cancelled else "", ui.message)
                ui.dirty = True
        except queue.Empty:
            pass
        if ui.running and ui.running.poll() is not None:
            code = ui.running.returncode
            ui.es_main.finish_game(ui.running, wait=False)
            ui.running = None
            # the game's options dialog (SELECT on the title) writes launcher.json: take it before any save_config of ours
            ui.es_main.reload_config(ui.data, ui.cfg)
            act = ui.es_main.after_game(code, self.auto_started)
            if act == "restart":               # the same command again (launch() re-reads the options just saved), the window stays hidden
                self.launch()
                if ui.running:
                    self.root.after(60, self.tick)
                    return
            self.auto_started = False
            ui.message = t("main.game_ended", code=code) if act == "launcher_error" else ""
            if act == "quit" and not self.has_report():
                self.quit()
                return
            ui.dirty = True
            self.pad.rearm()                   # held while the game had the pad: must be released first
            self.bring_back()
            self.check_crash(code)
            self.check_renderer()
        if not self._anim:                     # a running transition paints on its own 60 Hz schedule
            self.redraw()
        # 16 ms while a transition animates (60 Hz), relaxed otherwise: key presses redraw on
        # their own (press), the timer only serves the background thread and the game's end.
        # 8 ms while a worker thread reports progress (the queue is only read here), 16 ms in a
        # transition, relaxed on idle screens (a key press redraws on its own).
        working = ui.screen == "loading" or (ui.screen == "texpack" and ui.tp_state == "working")
        self.root.after(8 if working else 16 if ui.prev_img is not None else 60, self.tick)

    def has_report(self):
        """A crash report or a renderer report from the run that just ended: the launcher stays to show it."""
        ui = self.ui
        new = [p for p in ui.es_main.crash_reports(ui.data) if p not in getattr(self, "crashes_before", set())]
        return bool(new) or bool(ui.es_main.renderer_report(ui.data, getattr(self, "game_started", 0.0)))

    def check_crash(self, code):
        """A new report after the game ended: offer to open the folder, copy it or open an issue.
        A freeze report from a game that then ended normally is not a crash: no dialog."""
        ui = self.ui
        new = [p for p in ui.es_main.crash_reports(ui.data) if p not in getattr(self, "crashes_before", set())]
        if not new:
            return
        report = new[-1]
        if code == 0 and ui.es_main.crash_summary(report).get("kind") == "hang":
            return
        CrashDialog(self, report, code)

    def check_renderer(self):
        """The game started without Vulkan (it ran the slow software renderer, or stopped because
        --renderer vulkan allows no fallback): say so, with the report. A crash dialog, if one was
        just shown, comes first; this one waits behind it."""
        ui = self.ui
        found = ui.es_main.renderer_report(ui.data, getattr(self, "game_started", 0.0))
        if found:
            RendererDialog(self, found[0], found[1])

    def run(self):
        self.root.mainloop()


class RendererDialog:
    """"Vulkan did not start": open the folder, copy the report, open an issue. Nothing is sent."""

    def __init__(self, app: App, report: Path, result: str):
        tk = app.tk
        self.app, self.report, self.result = app, report, result
        self.top = tk.Toplevel(app.root)
        self.top.title(t("renderer.title"))
        self.top.resizable(False, False)
        self.top.transient(app.root)
        app.modal += 1
        self.top.bind("<Destroy>", lambda e: self._closed(e), add="+")
        body = t("renderer.body", file=str(report.name), folder=short_path(report.parent, 560))
        tk.Label(self.top, text=body, justify="left", wraplength=560, padx=18, pady=14).pack()
        tk.Label(self.top, text=t("main.version", version=app.ui._version()), fg="#888", font=("TkDefaultFont", 8)).pack(anchor="e", padx=10)
        row = tk.Frame(self.top)
        row.pack(pady=(0, 14))
        for label, fn in ((t("crash.open_folder"), self.open_folder), (t("crash.copy"), self.copy),
                          (t("crash.issue"), self.issue), (t("crash.close"), self.top.destroy)):
            tk.Button(row, text=label, command=fn, padx=8).pack(side="left", padx=6)
        self.status = tk.Label(self.top, text="", fg="#2a7")
        self.status.pack(pady=(0, 8))
        try:
            self.top.grab_set()
        except Exception:                      # noqa: BLE001
            pass

    def _closed(self, e):
        if e.widget is self.top and self.app.modal > 0:
            self.app.modal -= 1
            self.app.pad.rearm()

    def open_folder(self):
        try:
            open_folder(self.report.parent)
        except OSError as e:
            self.status.config(text=str(e))

    def copy(self):
        try:
            text = self.app.ui.es_main.scrub_paths(self.report.read_text(encoding="utf-8", errors="replace"))
            self.app.root.clipboard_clear()
            self.app.root.clipboard_append(text)
            self.status.config(text=t("crash.copied"))
        except OSError as e:
            self.status.config(text=str(e))

    def issue(self):
        import webbrowser
        webbrowser.open(self.app.ui.es_main.renderer_issue_url(self.report, self.result))


class CrashDialog:
    """"The game closed unexpectedly": four buttons, nothing is sent automatically."""

    def __init__(self, app: App, report: Path, code):
        tk = app.tk
        self.app, self.report = app, report
        self.top = tk.Toplevel(app.root)
        self.top.title(t("crash.title"))
        self.top.resizable(False, False)
        self.top.transient(app.root)
        app.modal += 1                                   # the pad must not drive the launcher behind
        self.top.bind("<Destroy>", lambda e: self._closed(e), add="+")
        body = t("crash.body", file=str(report.name), folder=short_path(report.parent, 560))
        tk.Label(self.top, text=body, justify="left", wraplength=560, padx=18, pady=14).pack()
        tk.Label(self.top, text=t("main.version", version=app.ui._version()), fg="#888", font=("TkDefaultFont", 8)).pack(anchor="e", padx=10)
        row = tk.Frame(self.top)
        row.pack(pady=(0, 14))
        for label, fn in ((t("crash.open_folder"), self.open_folder), (t("crash.copy"), self.copy),
                          (t("crash.issue"), self.issue), (t("crash.close"), self.top.destroy)):
            tk.Button(row, text=label, command=fn, padx=8).pack(side="left", padx=6)
        self.status = tk.Label(self.top, text="", fg="#2a7")
        self.status.pack(pady=(0, 8))
        try:
            self.top.grab_set()
        except Exception:                      # noqa: BLE001
            pass

    def _closed(self, e):
        if e.widget is self.top and self.app.modal > 0:
            self.app.modal -= 1
            self.app.pad.rearm()

    def open_folder(self):
        try:
            open_folder(self.report.parent)
        except OSError as e:
            self.status.config(text=str(e))

    def copy(self):
        try:
            text = self.app.ui.es_main.scrub_paths(self.report.read_text(encoding="utf-8", errors="replace"))
            self.app.root.clipboard_clear()
            self.app.root.clipboard_append(text)
            self.status.config(text=t("crash.copied"))
        except OSError as e:
            self.status.config(text=str(e))

    def issue(self):
        import webbrowser
        webbrowser.open(self.app.ui.es_main.issue_url(self.report))


def smoke(data: Path, kit: Path) -> int:
    """Open the real window for a moment and press keys: proves the Tk path
    (PhotoImage, bindings, timer) works. Used by the release checks."""
    app = App(Ui(data, kit))
    seq = ["Down", "Up", "Down", "Return", "e", "Down", "q", "Escape"]
    def press(i=0):
        if i < len(seq):
            app.root.event_generate(f"<{seq[i]}>")
            app.root.after(150, press, i + 1)
        else:
            app.root.after(200, app.root.destroy)
    app.root.after(300, press)
    app.run()
    print("gui smoke ok: screen =", app.ui.screen)
    return 0


def offer_migration(data: Path) -> None:
    """Data of an older version in its old folder: offer to COPY it into the portable
    folder (never move or delete). Declining is remembered."""
    import es_portable
    marker = data / ".migration-declined"
    old = es_portable.find_legacy(data)
    if not old or marker.exists():
        return
    import tkinter
    from tkinter import messagebox
    root = tkinter.Tk()
    root.withdraw()
    try:
        es_i18n.set_language(Ui(data, Path("/nonexistent-es-kit")).cfg["language"])
        if messagebox.askyesno(t("app.title") + " " + Ui(data, Path("/nonexistent-es-kit"))._version(), t("portable.migrate_ask", path=str(old), dest=str(data))):
            es_portable.migrate(old, data, log=lambda s: None)
        else:
            marker.write_text("declined\n")
    finally:
        root.destroy()


def es_portable_app_dir() -> Path:
    import es_portable
    return es_portable.app_dir()


def run_gui(data: Path, kit: Path, jobs: int) -> int:
    try:
        offer_migration(data)
    except Exception:                          # noqa: BLE001  a failed offer must not stop the launcher
        pass
    App(Ui(data, kit, jobs)).run()
    return 0


def shots(out: Path, data: Path, kit: Path, langs=None, confirm=None) -> None:
    """Write PNG screenshots of the four screens (no display needed)."""
    out.mkdir(parents=True, exist_ok=True)
    for lang in langs or ["en"]:
        ui = Ui(data, kit)
        ui.cfg["language"] = lang
        if confirm:
            ui.cfg["confirm"] = confirm
        es_i18n.set_language(lang)
        ui.text_cache.clear()
        ui.iso_status = ("ok", t("welcome.ok", title="DJMAX PORTABLE 3", id="ULKS46236") + "  -  game.iso")
        ui.sel["setup"] = 2
        ui.progress, ui.step = 0.42, "recomp"
        ui.message = ""
        sfx = '-' + confirm if confirm else ''
        for name in ("setup", "loading", "play", "options", "texpack", "invite", "calib_prompt", "appupdate"):
            ui.screen = name
            ui.prev_img = None
            if name == "options":
                for i, (tab, keys) in enumerate(OPTION_TABS):
                    ui.tab = i
                    ui.sel["options"] = min(2, len(keys) - 1)
                    ui.compose().convert("RGB").save(out / f"{lang}-options-{tab}{sfx}.png")
                ui.tab = 0
                continue
            ui.compose().convert("RGB").save(out / f"{lang}-{name}{sfx}.png")


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", type=Path)
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--langs", default="en")
    ap.add_argument("--confirm", default=None, choices=("auto", "circle", "cross"))
    ap.add_argument("--data", type=Path, default=Path("/nonexistent-es-data"))
    ap.add_argument("--kit", type=Path, default=Path("/nonexistent-es-kit"))
    a = ap.parse_args()
    if a.smoke:
        sys.exit(smoke(a.data, a.kit))
    shots(a.shots, a.data, a.kit, a.langs.split(","), a.confirm)
