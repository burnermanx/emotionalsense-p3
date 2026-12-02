"""Upscale a dump with an ncnn model (Python ncnn, Vulkan), same colour/alpha recipe as texpack/make_tex_pack.py
(bled straight colour through the model, alpha as a grey picture through the model, joined with no division).

  python3 -I ncnn_run.py <dump> <out> <param> <bin> <in blob> <out blob> <scale of one pass> [--passes N] [--cpu]
  e.g. ... ncnn/spanv4/spanv4.ncnn.param ncnn/spanv4/spanv4.ncnn.bin in0 out0 4
Prints one line per texture (name, w, h, ms) and a total; sizes below 8 px are skipped (as in metrics.py)."""
import importlib.util, os, sys, time
import numpy as np
import ncnn
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("mk", os.path.join(HERE, "..", "..", "texpack", "make_tex_pack.py"))
mk = importlib.util.module_from_spec(spec); spec.loader.exec_module(mk)

dump, out, param, binf, bin_, bout, scale = sys.argv[1:8]
scale = int(scale)
passes = int(sys.argv[sys.argv.index("--passes") + 1]) if "--passes" in sys.argv else 1
cpu = "--cpu" in sys.argv
os.makedirs(out, exist_ok=True)
net = ncnn.Net()
net.opt.use_vulkan_compute = not cpu
if not cpu:
    net.set_vulkan_device(0)
net.load_param(param); net.load_model(binf)
CTX = mk.CONTEXT

def run(arr):            # arr HxWx3 uint8 -> HxWx3 uint8 at scale**passes
    x = arr
    for _ in range(passes):
        t = np.ascontiguousarray(x.transpose(2, 0, 1).astype(np.float32) / 255.0)
        ex = net.create_extractor()
        ex.input(bin_, ncnn.Mat(t))
        _, o = ex.extract(bout)
        o = np.clip(np.array(o), 0, 1)
        x = (o.transpose(1, 2, 0) * 255 + 0.5).astype(np.uint8)
    return x

def run_padded(arr):
    h, w = arr.shape[:2]
    p = np.pad(arr, ((CTX, CTX), (CTX, CTX), (0, 0)), mode="symmetric")
    o = run(p)
    s = scale ** passes
    return o[CTX * s:(CTX + h) * s, CTX * s:(CTX + w) * s]

tot = 0.0
n = 0
# warm-up (pipeline creation) is not counted
for name in sorted(os.listdir(dump)):
    if not name.endswith(".png"):
        continue
    im = Image.open(os.path.join(dump, name))
    if min(im.size) < 8:
        continue
    col, a = mk.bleed_colour(im)
    t0 = time.time()
    rgb = run_padded(col)
    a_up = None
    if a is not None:
        a_up = run_padded(mk.grey3(a)).astype(np.float32).mean(axis=2)
    dt = time.time() - t0
    s = scale ** passes
    if rgb.shape[0] != im.size[1] * 4:      # a 2x model, or 3x: resize to 4x with Lanczos
        h4, w4 = im.size[1] * 4, im.size[0] * 4
        rgb = np.asarray(Image.fromarray(rgb, "RGB").resize((w4, h4), Image.LANCZOS))
        if a_up is not None:
            a_up = np.asarray(Image.fromarray(a_up.astype(np.uint8), "L").resize((w4, h4), Image.LANCZOS)).astype(np.float32)
    mk.save_png(mk.join_straight(rgb, a_up), os.path.join(out, name))
    tot += dt; n += 1
    print("%s %d %d %.1f" % (name, im.size[0], im.size[1], dt * 1000), flush=True)
print("TOTAL %d textures %.1f s" % (n, tot))
