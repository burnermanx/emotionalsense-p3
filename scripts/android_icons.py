#!/usr/bin/env python3
"""The Android launcher icon, from the same drawing as the desktop one (launcher/es_icon.py).

An adaptive icon (minSdk 26): a black background layer and a foreground layer with the round
button centred in the 108 dp canvas, 68 dp across, inside the 72 dp the launchers show and
close to the 66 dp safe zone, so every mask (circle, squircle, rounded square) keeps the whole
button. No name under it: at launcher size it would not be readable (es_icon leaves it out
below 96 px for the same reason).

    python3 scripts/android_icons.py      # rewrites android/app/src/main/res/mipmap-*/

The PNGs are committed; run this again only when the drawing changes.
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
CANVAS_DP, BUTTON_DP = 108, 68


def main() -> int:
    for name, scale in DENSITIES.items():
        canvas = round(CANVAS_DP * scale)
        button = round(BUTTON_DP * scale)
        layer = Image.new("RGBA", (canvas, canvas), (0, 0, 0, 0))
        icon = es_icon.render(button, with_text=False)
        off = (canvas - button) // 2
        layer.alpha_composite(icon, (off, off))
        out = RES / f"mipmap-{name}" / "ic_launcher_foreground.png"
        out.parent.mkdir(parents=True, exist_ok=True)
        layer.save(out, optimize=True)
        print(out.relative_to(ROOT), f"{canvas}x{canvas}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
