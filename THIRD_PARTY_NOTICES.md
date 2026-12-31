# Third-party notices

EmotionalSense itself (this repository, including the launcher and the
`psprecomp` runtime) is MIT licensed (`LICENSE`). The launcher package
carries the following third-party software. The game, its data and anything
derived from them are **not** part of any release.

| Component | Where | Licence | Source / notes |
|---|---|---|---|
| **pspdecrypt** | `kit/bin/pspdecrypt` (separate program, run by `subprocess`, never linked) | **GPL-3.0** | https://github.com/John-K/pspdecrypt at revision `c156627db7634d395c380c0a9589130f603307fc`; the source archive of that revision is attached to every release; see `licenses/pspdecrypt-SOURCE-OFFER.txt`. Built with our two patches (`packaging/`); the save decryption code comes from PPSSPP (GPL-2.0-or-later) |
| **libchdr** | `kit/bin/libchdr.so` or `chdr.dll`, loaded by the launcher with `ctypes` to read CHD disc images | BSD-3-Clause (`licenses/libchdr-LICENSE.txt`) | https://github.com/rtissera/libchdr at revision `47d794151b2b64f6aba60304e6480f4f5a2bc24b`, built by `release.yml`. It carries, compiled in: LZMA SDK 26.02 (public domain), miniz 3.1.2 (MIT), zstd 1.5.7 (BSD-3-Clause, dual GPL-2.0, used under BSD), dr_flac (public domain or MIT-0); their texts are in `licenses/libchdr-deps-LICENSES.txt`. No licence asks for the source to be attached |
| SDL2 | shared library beside the game | zlib | https://libsdl.org |
| FFmpeg (libavcodec, libavutil, libswresample) | shared libraries beside the game | **LGPL-2.1-or-later** (build without `--enable-gpl`) | BtbN/FFmpeg-Builds `lgpl-shared`, FFmpeg n8.1.3-1018-g945159fc5b (https://github.com/BtbN/FFmpeg-Builds, source https://git.ffmpeg.org/ffmpeg.git). Dynamically linked: replace the shared libraries in the game folder to use another build |
| zig 0.17.1 (Linux kit) | `kit/compiler/` | MIT; contains LLVM/clang/lld (Apache-2.0 with LLVM exceptions) and libc sources (glibc LGPL-2.1, musl MIT, mingw-w64) | https://ziglang.org |
| llvm-mingw (Windows kit) | `kit/compiler/` | Apache-2.0 with LLVM exceptions; mingw-w64 (ZPL-2.1, public domain, BSD parts), winpthreads (MIT) | https://github.com/mstorsjo/llvm-mingw |
| Python 3.13 and Tcl/Tk | launcher runtime | PSF-2.0; Tcl/Tk BSD-style | https://python.org, https://tcl.tk |
| PyInstaller (bootloader) | launcher executable | GPL-2.0 **with the bootloader exception** (the produced executable is not GPL) | https://pyinstaller.org |
| Pillow | launcher | MIT-CMU (HPND) | https://python-pillow.org |
| certifi (Mozilla CA bundle) | Linux launcher, last-resort certificates for downloads | MPL-2.0 | https://github.com/certifi/python-certifi |
| zig 0.17.1 / llvm-mingw (aarch64 and Windows arm64 kits) | `kit/compiler/` | as above | the same projects, aarch64 builds; SDL2 for Windows arm64 is built from the SDL2 2.30.9 source release |
| Exo 2 Italic (subset) | `assets/generated/Exo2-Italic.ttf` | SIL OFL 1.1 | https://github.com/google/fonts (`ofl/exo2`), commit pinned in `launcher/assets/fonts.json`; `licenses/OFL-exo2.txt` |
| Noto Sans JP, Noto Sans KR (subsets) | `assets/generated/NotoSans*-sub.ttf` | SIL OFL 1.1 | https://github.com/google/fonts (`ofl/notosansjp`, `ofl/notosanskr`); `licenses/OFL-notosans*.txt` |
| Real-ESRGAN: `realesrgan-ncnn-vulkan` and the model `realesr-animevideov3` (release `v0.2.5.0`, `realesrgan-ncnn-vulkan-20220424-<ubuntu|windows>.zip`) | PC: **not shipped**, downloaded on demand by the launcher into `<data>/tools/realesrgan` (pinned URL and sha256) to build the default AI texture pack. Android: the two model files (`realesr-animevideov3-x4.param`/`.bin`, 1.2 MB, unmodified) are inside the APK (`assets/texup`) | **BSD-3-Clause** (c) Xintao Wang, https://github.com/xinntao/Real-ESRGAN/blob/master/LICENSE, full text in `licenses/Real-ESRGAN-LICENSE.txt` (the ncnn-Vulkan port: MIT, https://github.com/xinntao/Real-ESRGAN-ncnn-vulkan) | https://github.com/xinntao/Real-ESRGAN . The textures it produces are made on the player's device from the player's own disc and are never distributed |
| ncnn 20261020 (`libncnn.so`, official Android prebuilt `ncnn-20261020-android-shared.zip`, sha256 pinned in `scripts/android_build_texup.sh`) | Android APK (`lib/<abi>/libncnn.so`), run by `libes_texup.so` (our `android/texup/es_texup.cpp`) | **BSD-3-Clause** (C) 2017 Tencent, https://github.com/Tencent/ncnn/blob/master/LICENSE.txt, full text with its third-party notices in `licenses/ncnn-LICENSE.txt` | https://github.com/Tencent/ncnn |
| astcenc 5.7.1 (ARM astc-encoder; source tarball `5.7.1.tar.gz`, sha256 pinned in `scripts/android_build_texup.sh`) | Android APK: compiled into `libes_texup.so` (the ASTC 4x4 encoder of the texture pack files, `--astc` / `--compress`); the PC does not use it | **Apache-2.0** (c) 2011-2026 Arm Limited, full text in `licenses/astcenc-LICENSE.txt` | https://github.com/ARM-software/astc-encoder . No source of it is in this repository |
| waifu2x-ncnn-vulkan 20250915 and its cunet models | **not shipped**: downloaded on demand by the launcher into `<data>/tools` (pinned URL and sha256) to build the optional AI texture pack | MIT (nihui) | https://github.com/nihui/waifu2x-ncnn-vulkan |
| ONNX Runtime 1.32.0 (CPU, CUDA) / onnxruntime-directml 1.24.4 | **not shipped**: the PyPI wheel is downloaded on demand into `<data>/tools/ort` (pinned URL and sha256) for the same purpose | MIT (Microsoft) | https://github.com/microsoft/onnxruntime |
| 4xTextureDAT2_otf (`4xTextureDAT2_otf_fp32_opset17.onnx`) | **not shipped**: downloaded on demand from its author's release into `<data>/tools/models` (pinned URL and sha256); used unmodified | **CC BY 4.0** (c) Philip Hofmann (Phhofm), https://creativecommons.org/licenses/by/4.0/ | https://github.com/Phhofm/models/releases/tag/4xTextureDAT2_otf . The textures it produces are made on the player's machine from the player's own disc and are never distributed |
| Jetpack Compose (UI, Foundation, Material 3; `compose-bom` 2025.05.00), `activity-compose` 1.10.1, `apksig` 9.1.1 | Android APK (the launcher's screens; `apksig` signs the game module on the device) | **Apache-2.0** (c) The Android Open Source Project, `licenses/AndroidX-apksig-LICENSE.txt` | Google Maven: https://developer.android.com/jetpack/androidx/releases/compose , https://android.googlesource.com/platform/tools/apksig |
| Vulkan loader | **not shipped**: the system's `libvulkan` is used | Apache-2.0 | provided by the graphics driver |

## Exit dialog text

`game/exit_text.c` holds the five "Quit the game? / YES / NO" prompts as 8-bit
coverage masks rasterised from **Noto Sans CJK Bold** (SIL OFL 1.1,
https://github.com/notofonts/noto-cjk) by `scripts/gen_exit_text.py`. The texts are
ours; the OFL permits embedding rasterised glyphs, and the masks are not a
font. No game art is used.

`game/speed_glyphs.c` holds the glyphs of the Respect speed label ("AV 2.3": `A`, `V`, the digits and the point) as 8-bit
coverage masks rasterised from the same **Noto Sans CJK Bold** (SIL OFL 1.1) by `scripts/gen_speed_glyphs.py`.

The fonts are subset to the characters the launcher's own text needs; the OFL
permits this and the subsets keep the reserved font name rules (they are not
sold on their own). Translations for Spanish, Japanese and Korean were written
by an AI assistant and are marked in their files as needing native review.

## AMD FidelityFX Super Resolution 1.0

The video upscaling shader of the engine (`psprecomp/shaders/video_fsr.comp`, compiled into the game) is derived from AMD's
FSR 1.0 (FidelityFX SDK 1.1.4, as ported to mpv by agyild).

```
Copyright (c) 2021-2024 Advanced Micro Devices, Inc. All rights reserved. MIT License:
Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation
files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy,
modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software
is furnished to do so, subject to the following conditions: The above copyright notice and this permission notice shall be
included in all copies or substantial portions of the Software.
THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE
WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR
COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE,
ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
```
