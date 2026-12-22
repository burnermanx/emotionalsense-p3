#!/usr/bin/env python3
"""The Android launcher icon, from the same artwork as the desktop one (launcher/assets/icon.png).

An adaptive icon (minSdk 26): a black background layer and a foreground layer with the artwork centred on its ring of
sound-wave bars, 70 dp across at the tips in the 108 dp canvas. The white ring and the letters stay inside the 66 dp safe
zone and the metal frame falls just outside the 72 dp the launchers show, so no mask cuts through it.

    python3 scripts/android_icons.py      # rewrites android/app/src/main/res/mipmap-*/

The round icon (android:roundIcon) has its own artwork, launcher/assets/icon_round.png: its rim is the 72 dp circle.

The PNGs are committed; run this again only when the artwork changes.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "launcher"))
import es_icon  # noqa: E402
from PIL import Image  # noqa: E402

RES = ROOT / "android" / "app" / "src" / "main" / "res"
DENSITIES = {"mdpi": 1.0, "hdpi": 1.5, "xhdpi": 2.0, "xxhdpi": 3.0, "xxxhdpi": 4.0}
CANVAS_DP, RING_DP = 108, 70
ROUND_DP = 72                              # the round artwork, edge to edge of what a circular mask shows
RING_X, RING_Y, RING_D = 512, 512, 924      # the sound-wave ring in the 1024 px artwork


def main() -> int:
    with Image.open(es_icon.MASTER) as im:
        art = im.convert("RGBA")
    half = round(RING_D * CANVAS_DP / RING_DP / 2)
    layer = art.crop((RING_X - half, RING_Y - half, RING_X + half, RING_Y + half))     # outside the art: transparent
    for name, scale in DENSITIES.items():
        canvas = round(CANVAS_DP * scale)
        out = RES / f"mipmap-{name}" / "ic_launcher_foreground.png"
        out.parent.mkdir(parents=True, exist_ok=True)
        layer.resize((canvas, canvas), Image.Resampling.LANCZOS).save(out, optimize=True)
        print(out.relative_to(ROOT), f"{canvas}x{canvas}")
        side = round(ROUND_DP * scale)
        fg = Image.new("RGBA", (canvas, canvas), (0, 0, 0, 0))
        with Image.open(es_icon.MASTER.with_name("icon_round.png")) as im:
            fg.alpha_composite(im.convert("RGBA").resize((side, side), Image.Resampling.LANCZOS), ((canvas - side) // 2,) * 2)
        fg.save(out.with_name("ic_launcher_round_foreground.png"), optimize=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
