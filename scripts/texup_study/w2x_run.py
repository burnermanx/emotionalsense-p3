"""waifu2x-ncnn-vulkan (cunet, noise 0, 4x) over a whole dump with the pack's recipe.
  python3 -I w2x_run.py <dump> <out> <waifu2x tool> <models-cunet dir>"""
import importlib.util, os, sys, tempfile, time
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("mk", os.path.join(HERE, "..", "..", "texpack", "make_tex_pack.py"))
mk = importlib.util.module_from_spec(spec); spec.loader.exec_module(mk)
dump, out, tool, models = sys.argv[1:5]
os.makedirs(out, exist_ok=True)
items = {n: mk.bleed_colour(Image.open(os.path.join(dump, n))) for n in sorted(os.listdir(dump))
         if n.endswith(".png") and min(Image.open(os.path.join(dump, n)).size) >= 8}
t0 = time.time()
with tempfile.TemporaryDirectory() as tmp:
    got = mk.ncnn_items(tool, ["-n", "0", "-m", models], items, tmp)
print("TOTAL %d textures %.1f s (CLI, includes process starts and PNG io)" % (len(got), time.time() - t0))
for n, (rgb, a) in got.items():
    mk.save_png(mk.join_straight(rgb, a), os.path.join(out, n))
