"""AI high-resolution textures, built on the player's machine from their own disc.

Nothing here ships in the packages except this code: the upscaling tools and models are downloaded
on demand from their official releases (URL and sha256 pinned below), into `<data>/tools`, and the
textures are collected from the game and upscaled into `<data>/textures`. Both stay on the
player's machine (they are derived from the disc). The hand-made texture folder (`texture_pack`
in launcher.json, or `<data>/textures/`) works without any of this.

Two models (cfg "texpack_model"):
  avideo4  the default, any Vulkan GPU (NVIDIA, AMD, Intel, Steam Deck): realesr-animevideov3 (the
           small SRVGGNet "Compact" model) through the official realesrgan-ncnn-vulkan, every texture
  dat2     "maximum": TextureDAT2 through ONNX Runtime (CUDA on Linux, DirectML on Windows, else the
           CPU: about an hour) for track and interface, waifu2x (cunet) for illustrations
A pack is made with one model (the marker says which); changing the model rebuilds it.

Steps (each one resumable, each one cancellable):
  1. tools    avideo4: realesrgan-ncnn-vulkan and its models. dat2: waifu2x-ncnn-vulkan, ONNX Runtime
              (a pinned wheel, unpacked into <data>/tools/ort) and the TextureDAT2 ONNX model
  2. dump     run the game headless along the dump routes (EMOTIONALSENSE_TEX_DUMP) on a scratch
              copy of the save, so the real save is never touched
  3. build    texpack/make_tex_pack.py: profile "avideo4" or profile "default"

Growing cache: with the pack on, the game writes to <data>/texqueue every texture it uses that the
pack does not have (EMOTIONALSENSE_TEX_QUEUE); `Job.run_queue` upscales those into the pack.

Licences, shown on the launcher screen and in THIRD_PARTY_NOTICES.md: Real-ESRGAN (realesr-animevideov3,
realesrgan-ncnn-vulkan) BSD-3-Clause (Xintao Wang) on ncnn (BSD-3-Clause, Tencent); waifu2x-ncnn-vulkan MIT
(nihui) with the waifu2x cunet models; ONNX Runtime MIT (Microsoft); 4xTextureDAT2_otf CC BY 4.0
(Philip Hofmann).
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import shutil
import ssl
import subprocess
import sys
import threading
import time
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import es_edition

ATTRIBUTION = ("Real-ESRGAN, realesr-animevideov3 and realesrgan-ncnn-vulkan (BSD-3-Clause, Xintao Wang); ncnn (BSD-3-Clause, Tencent); "
               "waifu2x-ncnn-vulkan and cunet models (MIT, nihui); ONNX Runtime (MIT, Microsoft); "
               "4xTextureDAT2_otf by Philip Hofmann (CC BY 4.0), "
               "https://creativecommons.org/licenses/by/4.0/ ; https://github.com/Phhofm/models")

COMPLETE_MARKER = ".es-complete"          # inside <data>/textures: the pack finished
DISABLED_DIR = "textures-disabled"        # a folder that does not exist: the game then loads no pack
QUEUE_DIR = "texqueue"                    # textures the game used that the pack lacks (growing cache)
ADDED_MARKER = ".added"                   # inside <data>/textures: rewritten after files were added; the running game rescans on it
STAGE_DIR, BATCH_DIR = "texstage", "texbatch"
AUTO_ENV = "EMOTIONALSENSE_TEXPACK_AUTO"  # on | off, wins over launcher.json "texpack_auto"
MODELS = ("avideo4", "dat2")              # cfg "texpack_model": the default first


@dataclass(frozen=True)
class Tool:
    name: str
    url: str
    sha256: str
    size_mb: int
    exe: str                 # path of the program inside the unpacked folder
    models: str              # a folder that must exist after unpacking
    dest: str = ""           # unpack into <tools>/<dest> (for an archive that has no top folder)


_W2X = "https://github.com/nihui/waifu2x-ncnn-vulkan/releases/download/20250915/"
_RE = "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/"   # the official release; has realesr-animevideov3
TOOLS: Dict[str, List[Tool]] = {
    "linux-x86_64": [
        Tool("realesrgan", _RE + "realesrgan-ncnn-vulkan-20220424-ubuntu.zip",
             "e5aa6eb131234b87c0c51f82b89390f5e3e642b7b70f2b9bbe95b6a285a40c96", 45,
             "realesrgan/realesrgan-ncnn-vulkan", "realesrgan/models", "realesrgan"),
        Tool("waifu2x", _W2X + "waifu2x-ncnn-vulkan-20250915-linux.zip",
             "848e0fba55657d34da90b775b8139e9806dc754798b029f95e106ba8850a731f", 35,
             "waifu2x-ncnn-vulkan-20250915-linux/waifu2x-ncnn-vulkan", "waifu2x-ncnn-vulkan-20250915-linux/models-cunet"),
    ],
    "windows-x86_64": [
        Tool("realesrgan", _RE + "realesrgan-ncnn-vulkan-20220424-windows.zip",
             "abc02804e17982a3be33675e4d471e91ea374e65b70167abc09e31acb412802d", 43,
             "realesrgan/realesrgan-ncnn-vulkan.exe", "realesrgan/models", "realesrgan"),
        Tool("waifu2x", _W2X + "waifu2x-ncnn-vulkan-20250915-windows.zip",
             "7425be94b94e4c8f37a1e433ac0e0100c43790e2c37418f4b65d8235adfbdc87", 34,
             "waifu2x-ncnn-vulkan-20250915-windows/waifu2x-ncnn-vulkan.exe", "waifu2x-ncnn-vulkan-20250915-windows/models-cunet"),
    ],
}

# TextureDAT2 as ONNX: the author's own release asset (CC BY 4.0), the same file the project's
# reference pack was made with.
MODEL_URL = ("https://github.com/Phhofm/models/releases/download/4xTextureDAT2_otf/"
             "4xTextureDAT2_otf_fp32_opset17.onnx")
MODEL_SHA256 = "1983ca762d159b33e029e36adfca3b90b7d934321f0d64ffb0a2ca692f682559"
MODEL_MB = 48

# ONNX Runtime wheels (PyPI, pinned). The launcher is frozen with Python 3.13; a run from source on
# 3.14 needs the cp314 wheels. {variant: {(system, python tag): (url, sha256, MB)}}
_PH = "https://files.pythonhosted.org/packages/"
ORT: Dict[str, Dict[Tuple[str, str], Tuple[str, str, int]]] = {
    "cpu": {   # onnxruntime 1.32.0
        ("linux", "cp313"): (_PH + "92/74/1f7c51522822e93aa91f633ebcd75688e2deebeca5901b2e6da8a8c5ad7c/onnxruntime-1.32.0-cp313-cp313-manylinux_2_28_x86_64.whl", "02ea12a28c069ea8510093d95a7f6ff8126bfd9fc5c0d3381c03b80fb2b424ba", 26),
        ("linux", "cp314"): (_PH + "94/b5/cd55e7f1dfcf2e5fbf3a6915a8c6b4cf81df091e81de2db40e58357ffba4/onnxruntime-1.32.0-cp314-cp314-manylinux_2_28_x86_64.whl", "48b878f9551d465aa79ee94ecaf49a1f6b5d27f2975efa775ded374db14d0af1", 26),
        ("windows", "cp313"): (_PH + "6f/ee/a776ccc71ba54de3739c20c7c815d9695c55db1d08e2b3c621452676c23f/onnxruntime-1.32.0-cp313-cp313-win_amd64.whl", "c7f9aa98036ba2a47aa041a4a8c6d0a1f7bfe1bde44c131dcd15ce334f2f148d", 16),
        ("windows", "cp314"): (_PH + "da/50/bcc038601b4c044f07925ac11dc04e8ad4bbea87db9b4b3a2ac0823c6ddb/onnxruntime-1.32.0-cp314-cp314-win_amd64.whl", "2b08ee990d00ab2ee129c5e039f7339963335a4d76f5bd22bfb4f896ae1cec0a", 17),
    },
    "dml": {   # onnxruntime-directml 1.24.4 (Windows, any GPU). NOT measured yet: needs a Windows machine with a GPU
        ("windows", "cp313"): (_PH + "60/53/2bd2696fac19cf8ca55496a0bcfe431f3aff9579eabbb0e231dc238acf6f/onnxruntime_directml-1.24.4-cp313-cp313-win_amd64.whl", "2f1031cb2281e5b27cca9efe0b9399317c7286e4d226f7a79d4ab79bbd94d19e", 24),
        ("windows", "cp314"): (_PH + "b7/04/816932a3ade867a687e406716ca76e0774c6b921545b45818e3ebfcc54ce/onnxruntime_directml-1.24.4-cp314-cp314-win_amd64.whl", "51d86bb949488e572b00422f344990a4a81d982416d73b6c0e4ced2bcd423d19", 25),
    },
    "cuda": {  # onnxruntime-gpu 1.32.0 (the PyPI build is CUDA 13.0); needs CUDA 13 and cuDNN 9 on the system (not downloaded: ~2 GB)
        ("linux", "cp313"): (_PH + "a9/b6/759cc7838e5640d30e365e3b8466987172526faabf1779f0bf776f566b1e/onnxruntime_gpu-1.32.0-cp313-cp313-manylinux_2_28_x86_64.whl", "d3cec70e7a7dcfb085e0e6458210211541a33ffbf89c6a6e4e3d6adf7262cd6d", 240),
        ("linux", "cp314"): (_PH + "3f/dd/96aa2326c63667e65282733ce6fa1206389f9f62a62d19187ffb4523b311/onnxruntime_gpu-1.32.0-cp314-cp314-manylinux_2_28_x86_64.whl", "98a4ec16dd3c39cff09f1fcbc11fe7cd8074d9953ee6ca3827d5c2847c2a92db", 240),
    },
}

# Measured on the development machine (RTX 3060: avideo4 on Vulkan 9 s for the 279 textures, DAT2 on CUDA 333 s; 16-thread
# CPU, ONNX Runtime: 58 min; the game dump about 10 minutes); the screen says "about".
ESTIMATE_MINUTES = 20          # the whole job on a GPU: downloads, dump, upscaling
ESTIMATE_MINUTES_AVIDEO4 = 15  # avideo4: the dump is nearly all of it
ESTIMATE_MINUTES_CPU = 75      # the same job on the CPU


class TexPackError(RuntimeError):
    pass


class Cancelled(TexPackError):
    pass


# -- what this machine can do -------------------------------------------------------------------

def platform_key() -> Optional[str]:
    """linux-x86_64 / windows-x86_64, or None: the upscaling tools have no arm64 build."""
    m = platform.machine().lower()
    arch = "x86_64" if m in ("x86_64", "amd64") else ("arm64" if m in ("arm64", "aarch64") else m)
    system = "windows" if sys.platform.startswith("win") else "linux" if sys.platform.startswith("linux") else sys.platform
    key = f"{system}-{arch}"
    return key if key in TOOLS else None


def arch_name() -> str:
    return platform.machine().lower() or "this CPU"


def vulkan_present() -> bool:
    """Is there a Vulkan loader? (The tools then fail on their own if there is no device.)"""
    import ctypes
    names = ("vulkan-1.dll",) if sys.platform.startswith("win") else ("libvulkan.so.1", "libvulkan.so")
    for n in names:
        try:
            ctypes.CDLL(n)
            return True
        except OSError:
            continue
    return False


def system_name() -> str:
    return "windows" if sys.platform.startswith("win") else "linux"


def py_tag() -> str:
    return f"cp{sys.version_info.major}{sys.version_info.minor}"


def cuda_present() -> bool:
    """Linux: are CUDA 13 and cuDNN 9 installed on the system (onnxruntime-gpu does not carry them)?
    The PyPI wheel pinned above (1.27 and later) is built with CUDA 13.0; CUDA 12 does not work with it."""
    import ctypes
    if system_name() != "linux":
        return False
    try:
        for n in ("libcudart.so.13", "libcublasLt.so.13", "libcublas.so.13", "libcurand.so.10", "libcudnn.so.9"):
            ctypes.CDLL(n)
        return True
    except OSError:
        return False


def cuda_hint() -> bool:
    """An NVIDIA driver is loaded but CUDA 13 + cuDNN 9 are not found: the job falls to the CPU, and says why."""
    return (system_name() == "linux" and not os.environ.get("ES_ORT_PATH")
            and os.path.exists("/proc/driver/nvidia/version") and not cuda_present())


CUDA_HINT = ("an NVIDIA graphics card was found, but CUDA 13 and cuDNN 9 are not installed (CUDA 12 does not work "
             "with the ONNX Runtime used here): TextureDAT2 runs on the processor")


def ort_variant() -> str:
    """cuda (Linux with CUDA), dml (Windows: DirectML, any GPU), else cpu."""
    if system_name() == "windows":
        return "dml" if (system_name(), py_tag()) in ORT["dml"] else "cpu"
    return "cuda" if cuda_present() and (system_name(), py_tag()) in ORT["cuda"] else "cpu"


def ort_wheel(variant: Optional[str] = None) -> Tuple[str, str, int]:
    v = variant or ort_variant()
    w = ORT[v].get((system_name(), py_tag()))
    if not w:
        raise TexPackError(f"no ONNX Runtime build pinned for {system_name()} Python {py_tag()}")
    return w


def wanted_model(cfg: dict) -> str:
    m = cfg.get("texpack_model", MODELS[0])
    return m if m in MODELS else MODELS[0]


def tools_for(key: str, model: str) -> List[Tool]:
    return [t for t in TOOLS[key] if t.name == ("realesrgan" if model == "avideo4" else "waifu2x")]


def uses_gpu(model: str = "dat2") -> bool:
    """avideo4 always runs on the Vulkan GPU; dat2 on CUDA/DirectML when there is one, else the CPU."""
    return model == "avideo4" or bool(os.environ.get("ES_ORT_PATH")) or ort_variant() != "cpu"


def estimate_minutes(model: str = "dat2") -> int:
    if model == "avideo4":
        return ESTIMATE_MINUTES_AVIDEO4
    return ESTIMATE_MINUTES if uses_gpu(model) else ESTIMATE_MINUTES_CPU


def download_size_mb(model: str = "dat2") -> int:
    k = platform_key()
    if not k:
        return 0
    tools = sum(t.size_mb for t in tools_for(k, model))
    if model == "avideo4":
        return tools
    try:
        ort = 0 if os.environ.get("ES_ORT_PATH") else ort_wheel()[2]
    except TexPackError:
        ort = 0
    return tools + ort + MODEL_MB


def pack_dir(data: Path) -> Path:
    return data / "textures"


def queue_dir(data: Path) -> Path:
    return data / QUEUE_DIR


def queue_count(data: Path) -> int:
    q = queue_dir(data)
    return sum(1 for _ in q.glob("*.png")) if q.is_dir() else 0


def compress_wanted() -> bool:
    """Pack files are compressed to BC7 (.estx: loaded without decoding, a quarter of the memory) where the GPU has it:
    every x86-64 PC and Windows on ARM. Linux on ARM keeps PNG (its GPUs are ASTC, which the PC tool does not write)."""
    import platform
    return platform.machine().lower() in ("x86_64", "amd64") or system_name() == "windows"


def glyph_keys(data: Path) -> set:
    """Textures the button rules of any edition repaint; they stay PNG. Each edition's game writes its own
    glyph_keys.txt in its folder (kr100: <data> itself, the others <data>/editions/<key>); the pack is shared, so
    this is the union."""
    out = set()
    for f in [data / "glyph_keys.txt", *sorted(data.glob("editions/*/glyph_keys.txt"))]:
        try:
            out |= {ln.strip() for ln in f.read_text().split() if ln.strip()}
        except OSError:
            pass
    return out


def convert_count(data: Path) -> int:
    """PNG files of the pack that `compress_pack` would turn into .estx (0 where compression is not wanted)."""
    d = pack_dir(data)
    if not compress_wanted() or not d.is_dir():
        return 0
    keep = glyph_keys(data)
    return sum(1 for f in d.glob("*.png") if f.stem not in keep and not f.with_suffix(".estx").exists())


def pack_textures(data: Path) -> int:
    """Distinct textures in the pack (a key with a .png and an .estx counts once)."""
    d = pack_dir(data)
    return len({f.stem for f in d.iterdir() if f.suffix in (".png", ".estx")}) if d.is_dir() else 0


def compress_pack(data: Path, game_exe: Path, log: Callable[[str], None] = lambda s: None,
                  folder: Optional[Path] = None) -> int:
    """Turn the PNG files of the pack into BC7 .estx with the game's own converter (`--compress-textures`, which leaves
    the button-rule textures as PNG); -> how many were converted. The PNG goes once its .estx is in place."""
    d = folder or pack_dir(data)
    if not compress_wanted() or not d.is_dir():
        return 0
    env = dict(os.environ)
    env["LD_LIBRARY_PATH"] = os.pathsep.join(x for x in (str(game_exe.parent), env.get("LD_LIBRARY_PATH", "")) if x)
    keep = d.parent / ".keep-png.txt"                 # the game keeps its own edition's glyph keys; the others come from here
    keep.write_text("".join(k + "\n" for k in sorted(glyph_keys(data))))
    env["EMOTIONALSENSE_KEEP_PNG"] = str(keep)
    try:
        r = subprocess.run([str(game_exe), "--compress-textures", str(d)], env=env, capture_output=True, text=True)
    finally:
        keep.unlink(missing_ok=True)
    m = re.search(r"compressed (\d+), failed (\d+)", r.stdout or "")
    if r.returncode != 0 or not m:
        raise TexPackError("compress: " + ((r.stderr or r.stdout or "").strip()[-200:] or f"exit {r.returncode}"))
    log(f"{m.group(1)} textures compressed (BC7)")
    return int(m.group(1))


def pack_built(data: Path) -> bool:
    return (pack_dir(data) / COMPLETE_MARKER).exists()


def pack_model(data: Path) -> str:
    """The model the finished pack was made with (a pack from before the marker knew it is dat2)."""
    try:
        return json.loads((pack_dir(data) / COMPLETE_MARKER).read_text()).get("model", "dat2")
    except (OSError, ValueError, AttributeError):
        return "dat2"


def needs_rebuild(data: Path, cfg: dict) -> bool:
    """A finished pack made with another model than the chosen one: it is replaced, never mixed."""
    return pack_built(data) and pack_model(data) != wanted_model(cfg)


def pack_env(data: Path, cfg: dict) -> Dict[str, str]:
    """Environment for the game: the pack when the option is on and built (plus the queue where new
    textures are collected), else a folder that does not exist so that nothing is loaded (the game
    would otherwise pick <data>/textures by itself)."""
    if cfg.get("texture_pack"):                       # a folder the player chose by hand (launcher.json)
        return {"EMOTIONALSENSE_TEX_PACK": str(cfg["texture_pack"])}
    if cfg.get("texpack", "off") == "on" and pack_built(data):
        queue_dir(data).mkdir(exist_ok=True)           # the game writes there but does not create it
        return {"EMOTIONALSENSE_TEX_PACK": str(pack_dir(data)), "EMOTIONALSENSE_TEX_QUEUE": str(queue_dir(data))}
    return {"EMOTIONALSENSE_TEX_PACK": str(data / DISABLED_DIR)} if pack_dir(data).exists() else {}


# -- download -----------------------------------------------------------------------------------

def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for blk in iter(lambda: f.read(1 << 20), b""):
            h.update(blk)
    return h.hexdigest()


# The frozen launcher carries an OpenSSL built on Ubuntu, which looks for certificates in /usr/lib/ssl only;
# SteamOS, Arch, Fedora and others keep them elsewhere ("unable to get local issuer certificate").
_CA_FILES = ("/etc/ssl/certs/ca-certificates.crt", "/etc/pki/tls/certs/ca-bundle.crt",
             "/etc/ssl/ca-bundle.pem", "/etc/pki/ca-trust/extracted/pem/tls-ca-bundle.pem", "/etc/ssl/cert.pem")


def ssl_context(ca_files=_CA_FILES) -> ssl.SSLContext:
    """The default verifying context, plus on Linux the system's certificate bundle, or certifi's when the system has none."""
    ctx = ssl.create_default_context()
    if sys.platform.startswith("linux"):
        for f in ca_files:
            if os.path.isfile(f):
                ctx.load_verify_locations(cafile=f)
                return ctx
        try:   # last resort, for a system with none of those files: the bundle packed with the launcher (fixed at build time)
            import certifi
            ctx.load_verify_locations(cafile=certifi.where())
        except (ImportError, OSError):
            pass
    return ctx


def download(url: str, sha256: str, dest: Path, progress: Callable[[float], None] = lambda f: None,
             cancelled: Callable[[], bool] = lambda: False) -> None:
    """Fetch `url` into `dest` (atomic), refusing a file whose sha256 differs from the pinned one."""
    if dest.exists() and sha256_file(dest) == sha256:
        progress(1.0)
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": "EmotionalSense-P3-launcher"})
    try:
        with urllib.request.urlopen(req, timeout=60, context=ssl_context()) as r, open(part, "wb") as out:
            total = int(r.headers.get("Content-Length") or 0)
            got = 0
            while True:
                blk = r.read(1 << 18)
                if not blk:
                    break
                out.write(blk)
                got += len(blk)
                if total:
                    progress(got / total)
                if cancelled():
                    raise Cancelled("cancelled")
    except (OSError, ValueError) as e:
        part.unlink(missing_ok=True)
        raise TexPackError(f"{url}: {e}")
    except Cancelled:
        part.unlink(missing_ok=True)
        raise
    if sha256_file(part) != sha256:
        part.unlink(missing_ok=True)
        raise TexPackError(f"{url}: the file does not match the pinned sha256")
    os.replace(part, dest)


def unpack(zip_path: Path, dest: Path) -> None:
    """Extract, refusing any member that would land outside `dest`."""
    root = dest.resolve()
    with zipfile.ZipFile(zip_path) as z:
        for m in z.infolist():
            target = (dest / m.filename).resolve()
            if root != target and root not in target.parents:
                raise TexPackError(f"{zip_path.name}: unsafe path {m.filename}")
        z.extractall(dest)


def ensure_tools(data: Path, progress: Callable[[float], None] = lambda f: None,
                 cancelled: Callable[[], bool] = lambda: False,
                 log: Callable[[str], None] = lambda s: None, model: str = "dat2") -> Dict[str, Path]:
    """-> {'waifu2x' or 'realesrgan': exe path}, downloading what is missing."""
    key = platform_key()
    if not key:
        raise TexPackError("unsupported platform")
    tools = tools_for(key, model)
    base = data / "tools"
    out: Dict[str, Path] = {}
    for i, t in enumerate(tools):
        exe, models = base / t.exe, base / t.models
        if not (exe.exists() and models.exists()):
            log(f"downloading {t.name}")
            z = base / "dl" / Path(t.url).name
            download(t.url, t.sha256, z, lambda f, i=i: progress((i + f * 0.9) / len(tools)), cancelled)
            unpack(z, base / t.dest if t.dest else base)
            z.unlink(missing_ok=True)
        if not sys.platform.startswith("win"):
            exe.chmod(0o755)
        if not (exe.exists() and models.exists()):
            raise TexPackError(f"{t.name}: unexpected archive layout")
        out[t.name] = exe
        progress((i + 1) / len(tools))
    return out


def ensure_ort(data: Path, progress: Callable[[float], None] = lambda f: None,
               cancelled: Callable[[], bool] = lambda: False,
               log: Callable[[str], None] = lambda s: None):
    """Import onnxruntime: from ES_ORT_PATH (the player's own, e.g. a venv's site-packages), else from the
    pinned wheel unpacked into <data>/tools/ort/<variant>. -> the module."""
    own = os.environ.get("ES_ORT_PATH")
    if own:
        sys.path.insert(0, own)
    else:
        variant = ort_variant()
        url, sha, _mb = ort_wheel(variant)
        dest = data / "tools" / "ort" / (variant + "-" + sha[:8])
        if not (dest / "onnxruntime").is_dir():
            log(f"downloading ONNX Runtime ({variant})")
            z = data / "tools" / "dl" / Path(url).name
            download(url, sha, z, progress, cancelled)
            shutil.rmtree(dest, ignore_errors=True)
            unpack(z, dest)
            z.unlink(missing_ok=True)
        sys.path.insert(0, str(dest))
    import onnxruntime
    return onnxruntime


def ensure_model(data: Path, progress: Callable[[float], None] = lambda f: None,
                 cancelled: Callable[[], bool] = lambda: False) -> Path:
    dest = data / "tools" / "models" / "4xTextureDAT2_otf_fp32_opset17.onnx"
    download(MODEL_URL, MODEL_SHA256, dest, progress, cancelled)
    return dest


# -- dump ---------------------------------------------------------------------------------------

def routes_dir() -> Path:
    here = Path(__file__).resolve().parent
    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS", here))
        if (base / "dump-routes").exists():
            return base / "dump-routes"
    return here.parent / "scripts" / "dump"


def texpack_dir() -> Path:
    here = Path(__file__).resolve().parent
    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS", here))
        if (base / "texpack").exists():
            return base / "texpack"
    return here.parent / "texpack"


# ES_APP_PTR of each edition (game/editions/<key>.h; a test keeps them equal): the .poke files hold KR 1.00's.
APP_PTR = {"kr100": 0xC8B30, "kr102": 0xCA330, "jp": 0xCA72C, "us100": 0xC89F0, "us101": 0xCA1B0, "us200": 0xC9F2C}


def route_script(name: str, edition: str = "kr100") -> Path:
    """scripts/dump/<name>_<edition>.script when the route needs a variant there, else <name>.script."""
    v = routes_dir() / f"{name}_{edition}.script"
    return v if v.exists() else routes_dir() / (name + ".script")


def route_poke(name: str, edition: str = "kr100") -> str:
    """The route's guest pokes (<name>.poke) with the scene machine pointer of the edition."""
    pf = routes_dir() / (name + ".poke")
    poke = pf.read_text().strip() if pf.exists() else ""
    return poke.replace("0xC8B30", "0x%X" % APP_PTR[edition]) if poke else ""


def read_routes() -> List[Tuple[str, int]]:
    out = []
    for ln in (routes_dir() / "routes.txt").read_text().splitlines():
        p = ln.split("#")[0].split()
        if len(p) == 2:
            out.append((p[0], int(p[1])))
    return out


def _link_dir(src: Path, dst: Path) -> None:
    """A link to a folder: a symlink, or a junction on Windows (no privilege needed)."""
    if sys.platform.startswith("win"):
        r = subprocess.run(["cmd", "/c", "mklink", "/J", str(dst), str(src)], capture_output=True, text=True)
        if r.returncode:
            raise TexPackError("mklink /J: " + (r.stderr or r.stdout).strip())
    else:
        os.symlink(src, dst)


EMPTY = Path("<empty save>")
PROFILE_FRAMES = 2700     # scripts/dump/profile.script: name entry, "Profile registered", save written


def has_save(ms: Path) -> bool:
    return any(ms.glob("PSP/SAVEDATA/*/SD.BIN"))


def scratch_data(data: Path, scratch: Path, ms: Optional[Path] = None, edition: str = "kr100") -> Path:
    """A throwaway data root for the dump runs, laid out like the player's (`--data <scratch> --edition <key>`): the
    disc and the module linked, the save COPIED (from `ms`, default the player's own). The routes finish songs, which
    makes the game write the save: it must be a copy. `data` is the root; an update edition (kr102, us101) has no disc
    of its own: the base edition's is linked where the host looks for it, and its PBOOT.PBP and DATA.TPA (in ms) go along."""
    if scratch.exists():
        shutil.rmtree(scratch, ignore_errors=True)
    scratch.mkdir(parents=True)
    ed = es_edition.EDITIONS[edition]
    src, dst = es_edition.edition_dir(data, edition), es_edition.edition_dir(scratch, edition)
    dst.mkdir(parents=True, exist_ok=True)
    disc_src = es_edition.edition_dir(data, ed.base) if ed.base else src
    disc_dst = es_edition.edition_dir(scratch, ed.base) if ed.base else dst
    disc_dst.mkdir(parents=True, exist_ok=True)
    _link_dir(disc_src / "disc", disc_dst / "disc")
    _link_dir(src / "module", dst / "module")
    for d_src, d_dst in ((src, dst), (disc_src, disc_dst)):       # the anti-copy check's sector table
        if (d_src / "disc_lba.txt").exists():
            shutil.copy2(d_src / "disc_lba.txt", d_dst / "disc_lba.txt")
    ms = ms if ms is not None else src / "ms"
    if ms != EMPTY and ms.exists():
        shutil.copytree(ms, dst / "ms")
    else:
        (dst / "ms").mkdir()
    if ed.base and (src / "ms" / "PSP" / "GAME").is_dir():
        shutil.copytree(src / "ms" / "PSP" / "GAME", dst / "ms" / "PSP" / "GAME", dirs_exist_ok=True)
    return scratch


def _run_game(game_exe: Path, scratch: Path, data: Path, cfg: dict, env_extra: dict, frames: int,
              timeout: int, cancelled: Callable[[], bool], edition: str = "kr100",
              log_to: Optional[Path] = None) -> int:
    """`log_to`: the game's scene log goes there (ES_DUMP_SCENELOG=1 turns it on: how a route is proved to reach its scenes)."""
    import es_env
    env = es_env.child_env()
    env.update({
        "EMOTIONALSENSE_CONFIRM": "circle", "EMOTIONALSENSE_POLL": "scene", "EMOTIONALSENSE_CLOCK": "virtual",
        "EMOTIONALSENSE_TEX_PACK": str(data / DISABLED_DIR),            # dump the originals
        "EMOTIONALSENSE_CRASH": "0", "SDL_AUDIODRIVER": "dummy", "SDL_VIDEODRIVER": "dummy",
    })
    env.update(env_extra)
    env["LD_LIBRARY_PATH"] = os.pathsep.join(d for d in (str(game_exe.parent), env.get("LD_LIBRARY_PATH", "")) if d)
    cmd = [str(game_exe), "--data", str(scratch), "--renderer", "vulkan", "--internal-scale", "1",
           "--frames", str(frames)]
    if edition != es_edition.DEFAULT:
        cmd += ["--edition", edition]
    t0 = time.time()
    if log_to is not None:
        env["EMOTIONALSENSE_LOG"] = "1"
    err = open(log_to, "wb") if log_to is not None else subprocess.DEVNULL
    p = subprocess.Popen(cmd, env=env, stdout=subprocess.DEVNULL, stderr=err)
    while p.poll() is None:
        if cancelled():
            p.terminate()
            p.wait(10)
            raise Cancelled("cancelled")
        if time.time() - t0 > timeout:
            p.kill()
            break
        time.sleep(0.5)
    if log_to is not None:
        err.close()
    return p.returncode


def bootstrap_profile(data: Path, game_exe: Path, cfg: dict, out: Path,
                      cancelled: Callable[[], bool], log: Callable[[str], None], edition: str = "kr100") -> Path:
    """The save the routes start from. With a save of the player's own, that is used. Without one the
    game asks for a player name on its first start, which would block every route: a throwaway
    profile is registered in a scratch folder (never in the player's data) and its `ms` is returned."""
    edata = es_edition.edition_dir(data, edition)
    if has_save(edata / "ms"):
        return edata / "ms"
    prof = out / ".profile"
    if has_save(prof / "ms"):
        return prof / "ms"
    log("no save yet: registering a throwaway profile for the dump")
    scratch = scratch_data(data, out / ".profile-run", ms=EMPTY, edition=edition)
    sms = es_edition.edition_dir(scratch, edition) / "ms"
    try:
        _run_game(game_exe, scratch, data,  cfg, {"EMOTIONALSENSE_SCRIPT": "@" + str(route_script("profile", edition))},
                  PROFILE_FRAMES, 300, cancelled, edition)
        if not has_save(sms):
            raise TexPackError("the game did not register a profile (is there a Vulkan device?)")
        shutil.rmtree(prof, ignore_errors=True)
        shutil.copytree(sms, prof / "ms")
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    return prof / "ms"


def dump_workers() -> int:
    """Routes run side by side: each game process uses about one core and the guest scheduler hands over between its
    own threads, so on a PC the routes do not slow each other. ES_DUMP_JOBS overrides (1 = one after the other)."""
    try:
        n = int(os.environ.get("ES_DUMP_JOBS", ""))
    except ValueError:
        n = (os.cpu_count() or 4) // 4
    return max(1, min(n, 4))


def dump_textures(data: Path, game_exe: Path, cfg: dict, out: Path,
                  progress: Callable[[float, int, int], None] = lambda f, i, n: None,
                  cancelled: Callable[[], bool] = lambda: False,
                  log: Callable[[str], None] = lambda s: None, timeout: int = 600,
                  workers: Optional[int] = None, edition: str = "kr100") -> int:
    """Run every route; -> number of distinct textures in out/all. Finished routes are kept
    (`<route>/.done`), so a cancelled run continues where it stopped. Routes are independent (each has its own
    scratch copy of the save and its own output folder), so `workers` of them run at once."""
    from concurrent.futures import ThreadPoolExecutor, as_completed
    routes = read_routes()
    out.mkdir(parents=True, exist_ok=True)
    ms = bootstrap_profile(data, game_exe, cfg, out, cancelled, log, edition)
    todo = [(n, f) for n, f in routes if not (out / n / ".done").exists()]
    done = len(routes) - len(todo)

    def one(name: str, frames: int) -> None:
        if cancelled():
            raise Cancelled("cancelled")
        scratch = scratch_data(data, out / (".scratch-" + name), ms=ms, edition=edition)
        try:
            rdir = out / name
            shutil.rmtree(rdir, ignore_errors=True)
            rdir.mkdir(parents=True)
            poke = route_poke(name, edition)
            log(f"route {name} ({frames} frames)")
            scene_log = out / (name + ".scene.log") if os.environ.get("ES_DUMP_SCENELOG") else None
            rc = _run_game(game_exe, scratch, data, cfg, {
                "EMOTIONALSENSE_POKE": poke, "EMOTIONALSENSE_TEX_DUMP": str(rdir),
                "EMOTIONALSENSE_SCRIPT": "@" + str(route_script(name, edition))}, frames, timeout, cancelled, edition,
                scene_log)
            if not any(rdir.glob("*.png")) and name != "boot":
                log(f"route {name}: no textures (exit {rc})")
            (rdir / ".done").write_text("ok\n")
            gk = es_edition.edition_dir(scratch, edition) / "glyph_keys.txt"      # the game wrote its button-rule keys there:
            if gk.is_file() and not (es_edition.edition_dir(data, edition) / "glyph_keys.txt").exists():   # keep them where the pack
                shutil.copy2(gk, es_edition.edition_dir(data, edition) / "glyph_keys.txt")                  # code looks, before a first play
        finally:
            shutil.rmtree(scratch, ignore_errors=True)

    progress(done / len(routes), done, len(routes))
    # the longest routes first, so the last one running is a short one
    todo.sort(key=lambda r: -r[1])
    with ThreadPoolExecutor(max_workers=workers or dump_workers()) as pool:
        futs = [pool.submit(one, n, f) for n, f in todo]
        try:
            for fut in as_completed(futs):
                fut.result()
                done += 1
                progress(done / len(routes), done, len(routes))
        except BaseException:
            for f in futs:
                f.cancel()
            raise
    progress(1.0, len(routes), len(routes))
    return merge_dump(out, [n for n, _ in routes])


def merge_dump(out: Path, names: List[str]) -> int:
    """The union of the routes' PNGs in out/all (one file per content key)."""
    allp = out / "all"
    allp.mkdir(exist_ok=True)
    n = 0
    for name in names:
        for f in sorted((out / name).glob("*.png")):
            dst = allp / f.name
            if not dst.exists():
                try:
                    os.link(f, dst)
                except OSError:
                    shutil.copy2(f, dst)
            n += 1
    return sum(1 for _ in allp.glob("*.png"))


# -- build --------------------------------------------------------------------------------------

def load_builder():
    """texpack/make_tex_pack.py as a module (it needs numpy and Pillow)."""
    import importlib.util
    d = texpack_dir()
    sys.path.insert(0, str(d))
    spec = importlib.util.spec_from_file_location("make_tex_pack", d / "make_tex_pack.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["make_tex_pack"] = mod
    spec.loader.exec_module(mod)
    return mod


def _low_priority_popen() -> dict:
    """subprocess.run arguments that start the child at low priority (nice 19, BELOW_NORMAL on Windows)."""
    if sys.platform.startswith("win"):
        return {"creationflags": 0x00004000}
    return {"preexec_fn": lambda: os.nice(19)}


def build_pack(data: Path, src: Path, tools: Dict[str, Path], model: Optional[Path],
               progress: Callable[[int, int], None] = lambda i, n: None,
               cancelled: Callable[[], bool] = lambda: False, which: str = "dat2",
               game_exe: Optional[Path] = None, log: Callable[[str], None] = lambda s: None,
               out: Optional[Path] = None, background: bool = False,
               on_spawn: Optional[Callable[[subprocess.Popen], None]] = None) -> int:
    """Upscale every PNG of `src` that the pack does not have yet into <data>/textures; -> how many
    textures `src` holds. `which` is the pack model: avideo4 (realesrgan-ncnn-vulkan, `model` unused) or dat2
    (TextureDAT2 through ONNX Runtime: import it first, ensure_ort)."""
    mk = load_builder()
    staged = out is not None                          # another folder (the auto upscaler's): the pack and its marker stay as they are
    out = out or pack_dir(data)
    out.mkdir(parents=True, exist_ok=True)
    if not staged:
        (out / COMPLETE_MARKER).unlink(missing_ok=True)
    if background:
        mk.NCNN_EXTRA, mk.NCNN_POPEN_KW = ["-t", "128"], _low_priority_popen()
        if on_spawn is not None:
            mk.NCNN_SPAWNED = on_spawn

    class A:                                         # what the builder reads from argparse
        pass
    a = A()
    a.dump, a.out, a.tmp = str(src), str(out), str(data / "tmp")
    a.classes = str(data / "tex_classes.txt")
    a.w2x_tool, a.w2x_models = str(tools.get("waifu2x", "")), mk.W2X_MODELS
    a.tool, a.ncnn_model = str(tools.get("realesrgan", "")), mk.AVIDEO4_MODEL
    a.fast_ncnn = False
    a.model, a.weights, a.providers, a.tile_max, a.fp16, a.device = "texturedat2-onnx", str(model), None, 512, "off", None
    a.progress, a.cancelled = progress, cancelled
    Path(a.tmp).mkdir(parents=True, exist_ok=True)
    names = sorted(n for n in os.listdir(a.dump) if n.endswith(".png"))
    todo = [n for n in names if not (out / n).exists() and not (out / (n[:-4] + ".estx")).exists()]
    if todo:
        st = mk.avideo4_pack(a, todo) if which == "avideo4" else mk.profile_pack(a, todo)
    else:
        st = {"done": 0, "failed": []}
    if cancelled():
        raise Cancelled("cancelled")
    if st["failed"]:
        raise TexPackError("failed: " + ", ".join(st["failed"][:5]))
    if staged:
        return len(names)
    if game_exe is not None:
        compress_pack(data, game_exe, log)
    (out / COMPLETE_MARKER).write_text(json.dumps({"textures": pack_textures(data), "model": which}) + "\n")
    return len(names)


class Job:
    """tools -> dump -> build, with one progress fraction for the whole thing."""
    WEIGHT = {"tools": 0.05, "dump": 0.60, "build": 0.35}

    def __init__(self, data: Path, game_exe: Path, cfg: dict,
                 progress: Callable[[float], None] = lambda f: None,
                 step: Callable[[str], None] = lambda s: None,
                 cancelled: Callable[[], bool] = lambda: False,
                 log: Callable[[str], None] = lambda s: None, edition: str = "kr100"):
        self.data, self.game_exe, self.cfg, self.edition = data, game_exe, cfg, edition
        self.progress, self.step, self.cancelled, self.log = progress, step, cancelled, log
        self.model = wanted_model(cfg)
        if self.model == "avideo4":
            self.WEIGHT = {"tools": 0.05, "dump": 0.85, "build": 0.10}

    def _frac(self, name: str, f: float) -> None:
        base = 0.0
        for k, w in self.WEIGHT.items():
            if k == name:
                break
            base += w
        self.progress(base + self.WEIGHT[name] * max(0.0, min(1.0, f)))

    def _prepare(self):
        if self.model == "avideo4":
            tools = ensure_tools(self.data, lambda f: self._frac("tools", f), self.cancelled, self.log, "avideo4")
            return tools, None
        tools = ensure_tools(self.data, lambda f: self._frac("tools", f * 0.3), self.cancelled, self.log, "dat2")
        ensure_ort(self.data, lambda f: self._frac("tools", 0.3 + f * 0.3), self.cancelled, self.log)
        if cuda_hint():
            self.log(CUDA_HINT)
        model = ensure_model(self.data, lambda f: self._frac("tools", 0.6 + f * 0.4), self.cancelled)
        return tools, model

    def run(self) -> int:
        if needs_rebuild(self.data, self.cfg):            # another model made the pack: start it over
            self.log(f"the pack was made with {pack_model(self.data)}: rebuilding with {self.model}")
            shutil.rmtree(pack_dir(self.data), ignore_errors=True)
        self.step("tools")
        tools, model = self._prepare()
        self.step("dump")
        dump_root = self.data / ("textures-dump" if self.edition == es_edition.DEFAULT else "textures-dump-" + self.edition)
        n = dump_textures(self.data, self.game_exe, self.cfg, dump_root,
                          lambda f, i, t: self._frac("dump", f), self.cancelled, self.log, edition=self.edition)
        if n == 0:
            raise TexPackError("the game produced no textures (is there a Vulkan device?)")
        self.log(f"{n} textures collected")
        self.step("build")
        count = build_pack(self.data, dump_root / "all", tools, model,
                           lambda i, t: self._frac("build", i / max(t, 1)), self.cancelled, self.model,
                           self.game_exe, self.log)
        self.progress(1.0)
        return count

    def _remark(self) -> None:
        """The marker's texture count after the pack changed (the model it names stays)."""
        (pack_dir(self.data) / COMPLETE_MARKER).write_text(
            json.dumps({"textures": pack_textures(self.data), "model": pack_model(self.data)}) + "\n")

    def run_queue(self) -> int:
        """Upscale the textures the game queued (<data>/texqueue) into the pack (with the model the pack was
        made with), then empty the queue."""
        q = queue_dir(self.data)
        if not queue_count(self.data):
            if convert_count(self.data):                   # nothing new, but a pack of PNG files to compress
                self.step("build")
                compress_pack(self.data, self.game_exe, self.log)
                self._remark()
                self.progress(1.0)
            return 0
        self.model = pack_model(self.data)
        self.WEIGHT = {"tools": 0.05, "dump": 0.0, "build": 0.95}
        self.step("tools")
        tools, model = self._prepare()
        self.step("build")
        n = build_pack(self.data, q, tools, model,
                       lambda i, t: self._frac("build", i / max(t, 1)), self.cancelled, self.model,
                       self.game_exe, self.log)
        for f in q.glob("*.png"):                      # everything in the queue is in the pack now
            if (pack_dir(self.data) / f.name).exists() or (pack_dir(self.data) / (f.stem + ".estx")).exists():
                f.unlink()
        self.progress(1.0)
        return n


# -- upscale new textures while the game runs (round 56) ---------------------------------------------

def auto_wanted(data: Path, cfg: dict) -> bool:
    """The background upscaler runs only with the pack on and built (never for a hand-chosen folder), the option on, and the
    pack's own model the small one: nothing is downloaded in the middle of a game, and dat2 is too heavy to run beside it."""
    v = os.environ.get(AUTO_ENV) or str(cfg.get("texpack_auto", "on"))
    return (v == "on" and not cfg.get("texture_pack") and cfg.get("texpack", "off") == "on" and pack_built(data)
            and not needs_rebuild(data, cfg) and pack_model(data) == "avideo4")


def tools_ready(data: Path) -> bool:
    key = platform_key()
    return bool(key) and all((data / "tools" / t.exe).exists() and (data / "tools" / t.models).exists()
                             for t in tools_for(key, "avideo4"))


def bump_added(data: Path) -> None:
    """Tell a running game that files were added: the marker's content changes (a counter), written beside it and renamed."""
    m = pack_dir(data) / ADDED_MARKER
    try:
        n = int(m.read_text().strip() or 0)
    except (OSError, ValueError):
        n = 0
    tmp = m.with_name(m.name + ".part")
    tmp.write_text(f"{n + 1}\n")
    os.replace(tmp, m)


SCENE_FILE, STATUS_FILE = ".scene", ".status"    # inside <data>/texqueue: the game writes the first (on a change), the launcher the second


def write_atomic(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".part")
    tmp.write_text(text)
    os.replace(tmp, path)


def game_in_match(data: Path) -> bool:
    """The game says it is in a match (scene 3) in <data>/texqueue/.scene: `play`, or `out` for menus and the song list.
    No file (an older game, or one that has not said yet) counts as outside, which is how the upscaler ran before round 64."""
    try:
        return (queue_dir(data) / SCENE_FILE).read_text().split()[0] == "play"
    except (OSError, IndexError):
        return False


class AutoUpscaler(threading.Thread):
    """While the game runs, and only outside a match (menus, song list; the game says so in texqueue/.scene): look at
    <data>/texqueue and upscale what the game queued, a few files at a time, at low priority, into a staging folder, then
    move the finished files into the pack (rename: the game never sees half a file) and bump `.added`. A match that starts
    in the middle of a batch kills the upscaler process: the files stay queued, nothing partial enters the pack, and the work
    resumes when the match is over (at once, not after `period`). Progress goes to texqueue/.status for the game's toast
    (`run <n left> <seq>`, `done <n made> <seq>`, `idle 0 <seq>`). `stop()` lets the batch in hand finish and ends."""

    def __init__(self, data: Path, game_exe: Path, cfg: dict, period: float = 30.0, batch: int = 8, min_age: float = 3.0,
                 log: Callable[[str], None] = lambda s: None, tick: float = 1.0, boot_wait: Optional[float] = None):
        super().__init__(daemon=True, name="texpack-auto")
        self.data, self.game_exe, self.cfg, self.period, self.batch, self.min_age, self.log, self.tick = \
            data, game_exe, cfg, period, batch, min_age, log, tick
        self.halt = threading.Event()
        self.abort = threading.Event()                    # a match began: the batch in hand is cut short
        self.lock = threading.Lock()
        self.child: Optional[subprocess.Popen] = None
        self.done = 0
        self.seq = 0
        self.was_play = False
        self.boot_wait = period if boot_wait is None else boot_wait

    def stop(self, wait: float = 300.0) -> None:
        self.halt.set()
        if self.is_alive():
            self.join(wait)

    def note(self, msg: str) -> None:
        self.log(f"{time.strftime('%H:%M:%S')} auto upscale: {msg}")

    def status(self, state: str, n: int = 0) -> None:
        self.seq += 1
        try:
            write_atomic(queue_dir(self.data) / STATUS_FILE, f"{state} {n} {self.seq}\n")
        except OSError:
            pass

    def in_match(self) -> bool:
        p = game_in_match(self.data)
        if p != self.was_play:
            self.note("match started" if p else "match over")
        self.was_play = p
        return p

    def spawned(self, proc: subprocess.Popen) -> None:
        with self.lock:
            self.child = proc
            if self.abort.is_set():
                proc.kill()

    def interrupt(self) -> None:
        with self.lock:
            self.abort.set()
            if self.child is not None and self.child.poll() is None:
                self.child.kill()

    def pending(self) -> List[Path]:
        q, pack, now = queue_dir(self.data), pack_dir(self.data), time.time()
        out = []
        for f in sorted(q.glob("*.png")) if q.is_dir() else []:
            if (pack / f.name).exists() or (pack / (f.stem + ".estx")).exists():
                f.unlink(missing_ok=True)                  # already in the pack
            elif now - f.stat().st_mtime >= self.min_age:   # the game may still be writing it
                out.append(f)
        return out

    def _watch(self, finished: threading.Event) -> None:
        while not finished.wait(min(self.tick, 0.1)):         # a tiny file read, so the tool is gone a tenth of a second after the match began
            if game_in_match(self.data):
                self.interrupt()
                return

    def process(self, files: List[Path]) -> int:
        """One batch: upscale into <data>/texstage, move into the pack, bump .added, drop them from the queue.
        Raises Cancelled when a match interrupted it (the files are still queued, the pack untouched)."""
        stage, batch, pack = self.data / STAGE_DIR, self.data / BATCH_DIR, pack_dir(self.data)
        for d in (stage, batch):
            shutil.rmtree(d, ignore_errors=True)
        batch.mkdir(parents=True)
        finished = threading.Event()
        watcher = threading.Thread(target=self._watch, args=(finished,), daemon=True, name="texpack-watch")
        self.abort.clear()
        self.child = None
        try:
            for f in files:
                shutil.copy2(f, batch / f.name)
            watcher.start()
            build_pack(self.data, batch, ensure_tools_present(self.data), None, which="avideo4", out=stage, background=True,
                       cancelled=self.abort.is_set, on_spawn=self.spawned)
            if self.abort.is_set():
                raise Cancelled("a match started")
            if self.game_exe is not None:
                compress_pack(self.data, self.game_exe, self.log, folder=stage)
            moved = 0
            for g in sorted(stage.iterdir(), key=lambda p: p.suffix != ".estx"):   # .estx first: a key with both uses it
                if g.suffix in (".png", ".estx"):
                    os.replace(g, pack / g.name)
                    moved += 1
            for f in files:
                f.unlink(missing_ok=True)
            if moved:
                try:
                    (pack / COMPLETE_MARKER).write_text(json.dumps({"textures": pack_textures(self.data), "model": "avideo4"}) + "\n")
                except OSError:
                    pass
                bump_added(self.data)
            return moved
        finally:
            finished.set()
            if watcher.is_alive():
                watcher.join(5)
            for d in (stage, batch):
                shutil.rmtree(d, ignore_errors=True)

    def _wait(self, seconds: float) -> None:
        """Sleep up to `seconds` in ticks; return early when the game leaves a match (work may be waiting) or stops."""
        end = time.time() + seconds
        while not self.halt.is_set() and time.time() < end:
            was = self.was_play
            if self.halt.wait(self.tick):
                return
            if self.in_match() is False and was:
                return

    def run(self) -> None:
        try:
            if sys.platform.startswith("win"):
                import ctypes
                ctypes.windll.kernel32.SetThreadPriority(ctypes.windll.kernel32.GetCurrentThread(), -1)
            else:
                os.nice(19)                               # Linux: this thread (and what it starts) only
        except Exception:                                 # noqa: BLE001  priority is a courtesy
            pass
        fails, burst = 0, 0
        self.halt.wait(self.boot_wait)                    # not while the game boots (measured: the first seconds lose frames)
        while not self.halt.is_set():
            if self.in_match():                           # never upscale during a match
                self.halt.wait(self.tick)
                continue
            files = self.pending()
            if files:
                self.status("run", len(files))
                self.note(f"batch start, {min(len(files), self.batch)} of {len(files)} queued")
                try:
                    n = self.process(files[:self.batch])
                    self.done += n
                    burst += n
                    fails = 0
                    self.note(f"batch end, {n} textures")
                except Cancelled:                         # a match began: the queue is intact, resume after it
                    self.note("batch interrupted by a match, files stay queued")
                    self.status("idle")
                    burst = 0
                except Exception as e:                    # noqa: BLE001  never take the game down; stop after 3 in a row
                    fails += 1
                    self.log(f"auto upscale: {e}")
                    if fails >= 3:
                        self.status("idle")
                        return
                continue                                  # more may be waiting: no sleep between batches
            if burst:
                self.status("done", burst)
                burst = 0
            self._wait(self.period)


def ensure_tools_present(data: Path) -> Dict[str, Path]:
    """The avideo4 tools if they are on disk (never downloads)."""
    key = platform_key()
    return {t.name: data / "tools" / t.exe for t in tools_for(key, "avideo4")}


def start_auto(data: Path, game_exe: Path, cfg: dict, log: Callable[[str], None] = lambda s: None) -> Optional[AutoUpscaler]:
    """Start the background upscaler beside a game that is starting, or None when it is not wanted (or nothing to use)."""
    if not (auto_wanted(data, cfg) and tools_ready(data)):
        return None
    shutil.rmtree(data / STAGE_DIR, ignore_errors=True)    # a batch cut short by a crash
    shutil.rmtree(data / BATCH_DIR, ignore_errors=True)
    u = AutoUpscaler(data, game_exe, cfg, log=log)
    u.start()
    return u
