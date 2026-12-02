#!/usr/bin/env bash
# The Android texture upscaler (round 41d): android/texup/es_texup.cpp + ncnn, and the model it runs.
# Run it after scripts/android_build_deps.sh (which empties the jniLibs folder it fills).
#   build-android/stage/<abi>/jniLibs/<abi>/libes_texup.so   the program (run as a process, like the other tools)
#   build-android/stage/<abi>/jniLibs/<abi>/libncnn.so       ncnn 20261020 (BSD-3-Clause, Tencent), the official prebuilt
#   astcenc 5.7.1 (Apache-2.0, ARM) is compiled into libes_texup.so: the pack is written as ASTC 4x4 .estx (round 41g)
#   build-android/stage/texup-assets/texup/realesr-animevideov3-x4.{param,bin}   from the official Real-ESRGAN release
#                                                            (BSD-3-Clause, Xintao Wang); the APK carries the model, no network at run time
# Nothing here comes from the game.
set -euo pipefail
export LC_ALL=C

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ABI="arm64-v8a"
NDK="${ANDROID_NDK_HOME:-$HOME/Android/Sdk/ndk/27.2.12479018}"
API="26"
while [[ $# -gt 0 ]]; do
    case "$1" in
        --abi) ABI="$2"; shift 2 ;;
        --ndk) NDK="$2"; shift 2 ;;
        --api) API="$2"; shift 2 ;;
        *) echo "usage: $0 [--abi arm64-v8a|x86_64] [--ndk <path>] [--api <level>]" >&2; exit 1 ;;
    esac
done
case "$ABI" in
    arm64-v8a) TRIPLE="aarch64-linux-android" ;;
    x86_64)    TRIPLE="x86_64-linux-android" ;;
    *) echo "unsupported ABI: $ABI" >&2; exit 1 ;;
esac

NCNN_URL="https://github.com/Tencent/ncnn/releases/download/20261020/ncnn-20261020-android-shared.zip"
NCNN_SHA="c2f866782cb6b8337bcd062f12b0da1b75e703f4e90fc7905d00c7c74d669a87"
ASTC_URL="https://github.com/ARM-software/astc-encoder/archive/refs/tags/5.7.1.tar.gz"
ASTC_SHA="37ff3928c4c156fb3ac0d1adb5df144ff9c5cdbc8a8e1ffeb20229cc7f35c767"
RE_URL="https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesrgan-ncnn-vulkan-20220424-ubuntu.zip"
RE_SHA="e5aa6eb131234b87c0c51f82b89390f5e3e642b7b70f2b9bbe95b6a285a40c96"

TOOLCHAIN="$NDK/toolchains/llvm/prebuilt/linux-x86_64"
CXX="$TOOLCHAIN/bin/${TRIPLE}${API}-clang++"
CC="$TOOLCHAIN/bin/${TRIPLE}${API}-clang"
STRIP="$TOOLCHAIN/bin/llvm-strip"
[[ -x "$CXX" ]] || { echo "Android NDK not found at $NDK" >&2; exit 1; }

DL="$ROOT/build-android/dl"
WORK="$ROOT/build-android/work/texup-$ABI"
JNILIBS="$ROOT/build-android/stage/$ABI/jniLibs/$ABI"
ASSETS="$ROOT/build-android/stage/texup-assets/texup"
mkdir -p "$DL" "$WORK" "$JNILIBS" "$ASSETS"

fetch() {   # url sha256 dest
    if [[ ! -f "$3" ]]; then
        echo "==> Downloading $(basename "$3")"
        curl -fsSL -o "$3.tmp" "$1"
        mv "$3.tmp" "$3"
    fi
    echo "$2  $3" | sha256sum -c --quiet - || { rm -f "$3"; echo "sha256 mismatch: $3" >&2; exit 1; }
}

fetch "$NCNN_URL" "$NCNN_SHA" "$DL/ncnn-20261020-android-shared.zip"
[[ -d "$WORK/ncnn" ]] || { mkdir -p "$WORK/ncnn"; unzip -q "$DL/ncnn-20261020-android-shared.zip" -d "$WORK/ncnn"; }
NCNN="$WORK/ncnn/ncnn-20261020-android-shared/$ABI"

fetch "$RE_URL" "$RE_SHA" "$DL/realesrgan-ncnn-vulkan-20220424-ubuntu.zip"
unzip -qo -j "$DL/realesrgan-ncnn-vulkan-20220424-ubuntu.zip" \
    models/realesr-animevideov3-x4.param models/realesr-animevideov3-x4.bin -d "$ASSETS"

fetch "$ASTC_URL" "$ASTC_SHA" "$DL/astc-encoder-5.7.1.tar.gz"
[[ -d "$WORK/astc/astc-encoder-5.7.1" ]] || { mkdir -p "$WORK/astc"; tar xzf "$DL/astc-encoder-5.7.1.tar.gz" -C "$WORK/astc"; }
ASTC_SRC="$WORK/astc/astc-encoder-5.7.1/Source"
case "$ABI" in    # the ISA switches of astcenc's own CMake (NEON on arm64, SSE2 on the x86-64 emulator)
    arm64-v8a) ASTC_DEFS="-DASTCENC_NEON=1 -DASTCENC_SVE=0 -DASTCENC_SSE=0 -DASTCENC_AVX=0 -DASTCENC_POPCNT=0 -DASTCENC_F16C=0" ;;
    x86_64)    ASTC_DEFS="-DASTCENC_NEON=0 -DASTCENC_SVE=0 -DASTCENC_SSE=20 -DASTCENC_AVX=0 -DASTCENC_POPCNT=0 -DASTCENC_F16C=0 -msse2" ;;
esac
ASTC_OBJS=()
for f in "$ASTC_SRC"/astcenc_*.cpp; do
    o="$WORK/astc_$(basename "$f" .cpp).o"
    [[ -f "$o" ]] || "$CXX" -O3 -std=c++14 -fPIC -ffp-contract=off $ASTC_DEFS -c "$f" -o "$o"
    ASTC_OBJS+=("$o")
done

PAGE_FLAGS="-Wl,-z,max-page-size=16384 -Wl,-z,common-page-size=16384"
"$CC" -O2 -c -I"$ROOT/psprecomp/include" "$ROOT/psprecomp/src/tex_png.c" -o "$WORK/tex_png.o"
"$CC" -O2 -c -I"$ROOT/psprecomp/include" "$ROOT/psprecomp/src/tex_compress.c" -o "$WORK/tex_compress.o"
"$CXX" -O2 -std=c++17 -fPIE -pie $PAGE_FLAGS -I"$NCNN/include" -I"$ASTC_SRC" \
    "$ROOT/android/texup/es_texup.cpp" "$WORK/tex_png.o" "$WORK/tex_compress.o" "${ASTC_OBJS[@]}" \
    -L"$NCNN/lib" -lncnn -lz -llog -o "$JNILIBS/libes_texup.so"
"$STRIP" --strip-unneeded "$JNILIBS/libes_texup.so"
cp "$NCNN/lib/libncnn.so" "$JNILIBS/libncnn.so"
echo "es_texup ($ABI): $JNILIBS/libes_texup.so, model in $ASSETS"
