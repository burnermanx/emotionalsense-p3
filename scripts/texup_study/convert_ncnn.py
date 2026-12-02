"""Convert an .pth upscaler (ESRGAN/Compact/SPAN...) to ncnn through spandrel + torchscript + pnnx.
usage: python3 -I convert_ncnn.py model.pth outdir name   (needs torch, spandrel, pnnx)"""
import os, subprocess, sys
import torch
from spandrel import ModelLoader

pth, out, name = sys.argv[1:4]
out = os.path.abspath(out)
os.makedirs(out, exist_ok=True)
m = ModelLoader().load_from_file(pth)
print(name, m.architecture.name, "scale", m.scale)
net = m.model.eval()
pt = os.path.join(out, name + ".pt")
torch.jit.trace(net, torch.rand(1, 3, 64, 64)).save(pt)
subprocess.check_call([os.path.join(os.path.dirname(sys.executable), "pnnx"), pt,
                       "inputshape=[1,3,64,64]", "inputshape2=[1,3,96,96]", "fp16=0"], cwd=out)
