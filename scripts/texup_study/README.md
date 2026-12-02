# Study of real-time texture upscalers (round 41, U3)

Research code, not built by the project and not shipped. The three filters compared in `docs/tex-upscale.md`
(`filters.c`: Lanczos-3, MMPX core rules, Anime4K-lite) and the two tools that measured them. Only Lanczos went into the
renderer (`psprecomp/src/tex_upscale.c`).

    gcc -O2 filters.c bench.c <psprecomp>/src/tex_png.c -I<psprecomp>/include -lm -lz -o bench
    ./bench lanczos 4 <dump dir> <out dir>        # one PNG per texture, times per texture on stdout
    python3 metrics.py nearest bilinear lanczos mmpx anime4k ref   # ES_DUMP=<dump> ES_REF=<reference pack> ES_CLASSES=<data>/tex_classes.txt (made by the pack build, local), run in the folder with the up_<algo>/ dirs

The dump (`EMOTIONALSENSE_TEX_DUMP`) and the reference pack are the user's own game data and stay outside the repository.

## Round 41c: neural candidates through ncnn

    python3 -I convert_ncnn.py model.pth <outdir> <name>          # spandrel + torchscript + pnnx (torch, spandrel, pnnx in a venv)
    python3 -I ncnn_run.py <dump> <out> <param> <bin> <in> <out> <scale> [--passes 2]   # Python ncnn on Vulkan, the pack's colour/alpha recipe
    python3 -I w2x_run.py <dump> <out> <waifu2x tool> <models-cunet>                  # waifu2x cunet, the pack's illustration path

`metrics.py` then compares each `up_<name>/` with the pure TextureDAT2 pack (`ES_REF`). Models, dumps and outputs stay outside the repository.
