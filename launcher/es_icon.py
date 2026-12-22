"""The application icon: the project's artwork, launcher/assets/icon.png (1024 px), scaled with Pillow.

    python3 launcher/es_icon.py --out DIR [--docs docs/icon.png] [--c game/app_icon.c]

writes icon-<n>.png for 16..512 px and icon.ico (16..256) into DIR; --docs writes the 512 px copy the README shows and
--c the 64 px pixels of the game window's icon. `render(size)` is what the launcher and the packaging scripts call.
The Android icon is scripts/android_icons.py.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Optional

from PIL import Image

MASTER = Path(__file__).resolve().parent / "assets" / "icon.png"
SIZES = (16, 24, 32, 48, 64, 128, 256, 512)


def render(size: int) -> Image.Image:
    with Image.open(MASTER) as im:
        return im.convert("RGBA").resize((size, size), Image.Resampling.LANCZOS)


def c_source() -> str:
    data = render(64).tobytes()
    rows = "".join("    " + ", ".join(f"0x{b:02x}" for b in data[i:i + 16]) + ",\n" for i in range(0, len(data), 16))
    return ("/* Generated from launcher/assets/icon.png by launcher/es_icon.py --c. Do not edit. */\n"
            '#include "app_icon.h"\n\n'
            "const int es_app_icon_w = 64;\nconst int es_app_icon_h = 64;\n"
            "const unsigned char es_app_icon_rgba[] = {\n" + rows.rstrip(",\n") + "\n};\n")


def write_all(out: Path, docs: Optional[Path] = None) -> None:
    out.mkdir(parents=True, exist_ok=True)
    big = render(512)
    for n in SIZES:
        (big if n == 512 else render(n)).save(out / f"icon-{n}.png")
    big.save(out / "icon.ico", sizes=[(n, n) for n in SIZES if n <= 256])
    if docs is not None:
        docs.parent.mkdir(parents=True, exist_ok=True)
        big.save(docs, optimize=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--docs", type=Path, help="also write the 512 px copy here")
    ap.add_argument("--c", type=Path, help="also write the game window's icon (game/app_icon.c)")
    a = ap.parse_args()
    write_all(a.out, a.docs)
    if a.c is not None:
        a.c.write_text(c_source())
    print("icons:", a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
