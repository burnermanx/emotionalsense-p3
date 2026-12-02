# Real-time texture upscale (`--tex-upscale`)

`--tex-upscale off|lanczos` (`EMOTIONALSENSE_TEX_UPSCALE`; launcher "Texture upscale" on PC, in the RecompLauncher and on Android;
default **off**). Vulkan renderer only. A texture the game uploads is replaced by a 4x copy made on a helper thread, drawn the way a
pack texture is (`vk_pack_entry`, `uv_scale` 4: the UVs stay in original texels). **Priority: pack, then this, then the game's own
texture.** A texture with a file in `<data>/textures/` is never touched by it.

## What it takes and when

- Only textures that come back: the same (address, content) seen in three different batches (the rule of the texture dump), which
  keeps out what the game builds per frame (text, counters, the fonts). Video and other textures in VRAM are never taken; neither
  are textures under 8x8 (fills) or ones whose 4x copy does not fit a staging slot (12 MiB).
- The texture is decoded once on the render thread (the same decode as a normal upload), queued, upscaled by one helper thread, and
  inserted in a table. Until it is there the original is drawn; when it is, the next batch that uses the texture finds it (a cache
  entry with another scale is not a hit) and uploads the 4x image. The swap happens about three frames plus the queue after the first
  sighting (the order of a tenth of a second on a screen's first textures). Nothing waits for it: the render thread is never held up
  by a filter.
- Budget: `EMOTIONALSENSE_TEX_PACK_MAX` MiB (default 1024), shared in spirit with the pack's. Memory is one 4x RGBA copy on the CPU
  (kept, as the pack's are) and one on the GPU: 2.6 MiB each on average, 123 MiB for the 47 textures the fast gameplay route shows.
- `renderer.log` says `tex upscale: lanczos 4x ...` when on; the end of the log says how many textures, how many MiB and the
  average time on the helper.

## Study (round 41): which filter

Compared on the user's own dump of 286 textures (never in the repository; the dump and the reference pack stay on the user's
machine; the tools are `scripts/texup_study/`) against the reference pack, 4xTextureDAT2 on every texture (`pack_gpu`), all at 4x. 279
textures are 8x8 or larger and enter the averages. The three candidates were written for this study from their descriptions
(`scripts/texup_study/filters.c`): **Lanczos-3** on premultiplied colour; **MMPX**, the core rules only (the paper's extra
thin-line cases are not there); **Anime4K-lite**, the first Anime4K's push-colour and push-gradient passes over a bilinear 2x, twice
for 4x, not the network of the later versions. Two baselines: nearest (what the 1x texture gives with a nearest sampler) and bilinear 4x.

| filter | closeness to DAT2, PSNR dB (all / track / interface / illustration) | sharpness g95 (reference 33.7) | ringing: pixels over the source's local range, % (max levels) | dark fringe at translucent edges, % of those | ms per texture, mean (128x128 / 256x256 / 512x256) | texels changed vs nearest |
|---|---|---|---|---|---|---|
| nearest | 24.0 / 24.7 / 25.6 / 21.5 | 36.9 (blocky) | 0 | 3.2 | 0 | 0 |
| bilinear | 25.5 / n.a. / 28.4 / n.a. | 23.3 | 0 | 2.3 | n.a. | 60 % |
| **Lanczos-3** | **27.3 / 25.8 / 31.0 / 22.7** | 28.0 | 0.64 (78) | 2.6 | 9.0 (3.6 / 14.5 / 29.4) | 59 % |
| MMPX (core) | 23.7 / 24.7 / 25.6 / 20.8 | 36.9 (blocky) | 0 | 3.2 | 1.1 (0.5 / 1.6 / 4.0) | 0.8 % |
| Anime4K-lite | 23.8 / 24.5 / 25.9 / 20.7 | 23.5 | 0 (13) | 2.0 | 84.6 (36 / 138 / 273) | 63 % |
| DAT2 (reference) | 138 | 33.7 | 7.0 (255) | 2.9 | 5 minutes for the 286 on an RTX 3060 | 65 % |

(Per-class cells for bilinear were not computed. "g95" is the 95th percentile of the luma gradient; it rises with blockiness, so
it is read next to the PSNR. Times: one thread, -O2, a 16-thread desktop; the 512x256 textures are 44 of 286.)

- **MMPX does nothing here.** It needs exact repeated texels; these textures are smooth (gradients, photographs, 4444 and
  palettes with many entries), and it changed 0.8 % of the texels, the rest is nearest. Fast, and useless for this art.
- **Anime4K-lite is blurrier than bilinear and 10x slower than Lanczos**: its push passes act on thin dark lines, which these
  textures hardly have, and it ends no closer to DAT2 than nearest. The real thing is a neural network; not tried.
- **Lanczos is the closest to DAT2 in every class** (+1.8 dB over bilinear overall, +2.6 dB on the interface), crisper than bilinear
  (g95 28.0 against 23.3), with a mild ringing (0.64 % of the pixels, up to 78 levels, against the AI's 7 % and 255) and no
  halo: it runs on premultiplied colour and is clamped to the alpha (the dark fringe is the sources' own). It does not invent
  detail, which DAT2 does; the gain is crispness, not content.
- Seen in a capture (gameplay fast route, 4x, Lanczos against off): the OFF boxes and thin lines of the mode strip are visibly
  crisper, no halos; 11 to 30 % of the pixels of the picture differ by more than 8 levels.

Run time on the target phone is estimated, not measured (no build was installed): a Kryo-class core of the Zenfone Max Pro M1 is
about 3 to 4 times slower than the desktop core, so about 11 ms for a 128x128, 50 ms for a 256x256 and 100 ms for a 512x256, one
little-core thread, a second or two for a screen's first textures. Memory is the real cost there: 2.6 MiB of graphics memory per
texture on top of what the phone already uses.

## Study (rounds 41c and 41d): which model for the pack

The pack (not this real-time filter) is where the AI model goes. Candidates converted or run with ncnn 1.0.20261020, compared on the
279 textures of 8 px or more of the local dump against **TextureDAT2 on every texture** (PSNR in dB over all / track / interface /
illustration; g95 = sharpness, DAT2 43.5; over% = pixels past the source's local range, halo, DAT2 3.1; time of the model alone on an RTX 3060
through Vulkan; the Zenfone Max Pro M1 column is the CPU, 4 threads, ms for 128x128 / 256x256 / 512x256 colour, textures with alpha cost twice):

| model | licence | PSNR vs DAT2 | g95 | over% | PC Vulkan, 279 textures | Zenfone CPU | pack on the phone |
|---|---|---|---|---|---|---|---|
| Lanczos | (filter) | 24.8 / 25.9 / 25.0 / 24.2 | 27.7 | 0.44 | about 1 s | 9 / 35 / 70 | minutes |
| **avideo4**: realesr-animevideov3 (SRVGGNet Compact) | BSD-3 (Real-ESRGAN) | **26.9 / 27.0 / 27.5 / 26.0** | 37.5 | 2.2 | **8.7 s** | **553 / 1840 / 3590** | upscale **593 s** for 263 textures (measured in the app, es_texup); with the game dump, 3147 s |
| anime6b: RealESRGAN x4plus anime 6B (RRDB) | BSD-3 | 26.4 / 26.3 / 26.8 / 26.0 | 44.7 | 3.5 | 28.6 s | 5926 / ~21 s / ~40 s | about 100 min |
| spanv4: 4x-PBRify UpscalerSPANV4 (SPAN) | CC0 | 25.5 / 26.5 / 25.9 / 24.6 | 35.1 | 2.3 | 8.8 s | 541 / 1815 / 3400 | about 9 min |
| hdcube4 (RRDB 23) / hdcubec2 (Compact, 2x2) | repo licence forbids modified weights | 26.1 / 23.3 | 39.5 / 43.6 | 1.9 / 8.9 | 83 s / 18.5 s | hours | not usable |
| waifu2x cunet (noise 0, 2 passes) | MIT | 26.5 / 26.6 / 27.2 / 25.5 | 40.5 | 1.5 | 52 s | ~3.3 / ~12 / ~25 s | about 58 min |
| TextureDAT2 (reference) | CC BY 4.0 | 138 | 43.5 | 3.1 | 5.5 min with ORT CUDA | about 8 h | not viable |

TextureDAT2 **does not convert to ncnn**: its window attention uses 5- and 6-dimensional tensors (`Tensor.reshape`, `torch.unbind`
left by pnnx) and ncnn has 4 at most. DAT, RGT and SwinIR have the same limit. Vulkan on the phone's Adreno 512 is slower than its
CPU for every model (avideo4 128x128: 1085 ms against 553), so the Android build runs ncnn on the CPU.

**Decision (round 41d, after the user compared captures at 4x):** avideo4 is the default pack on every platform: small, BSD-3,
ready-made ncnn files in the official release, clean edges that kept detail better than the DAT2 mix in places, 100 s on a PC and a
phone-sized cost. TextureDAT2 through ONNX Runtime stays as "Maximum" (sharper, invents detail, needs CUDA or DirectML to be bearable).
One model per pack: changing it rebuilds the pack. The recipe around the model is shared by every path (bleed the colour of transparent
texels from the visible ones, reflect 8 px around, colour and alpha through the model, join with no division); the pad is there because
`realesrgan-ncnn-vulkan` turns a texture 8 px high or less (the 1x1, 4x4 and 64x8 plain fills) into black without it.

## Round 41g: the pack loads in the background and is stored compressed

**Why.** With the pack on, the Zenfone took 28.2 s from the launcher's start to the first picture and a PC 5.8 s: `pack_scan()` decoded the whole pack
on one thread before the first frame (a decode on first use on the render thread was tried before and underran the audio). The pack is also the
memory problem on a phone: 263 textures are 670 MiB as RGBA8 in RAM and as much again on the GPU.

**Background loading.** Helper threads (`EMOTIONALSENSE_PACK_THREADS`, 3, nice +10) read the files while the game runs on the original textures; a
texture changes to its pack version the first time a batch asks for it after its file is ready, so the render thread never waits; a file the
game asked for goes to the front; during a song a file that became ready in that scene is held until the next one (`EMOTIONALSENSE_PACK_DELAY_MS`
proved it: 605 lookups held in a 55 ms-a-file run, none swapped inside the song). On the phone, no extra stalls: the frames over 100 ms at 7 s and 10 s
(title transitions) are the same with no pack at all, and the audio underruns stay at 0.

**Formats, measured on the user's 272-file PC pack (182 MiB of PNG) and the phone's 263 files.** PSNR against the PNG, mean of the textures
(RGBA), then in the picture at 4x (gameplay_fast route, 3 captures, pack as PNG against pack as BC7):

| format | encoder (licence) | on disk | RAM and GPU | PSNR (mean / min) | encode, all textures |
|---|---|---|---|---|---|
| PNG | (the pack's own) | 182 MiB (PC), 250 MiB (phone) | RGBA8: 683 MiB (PC), 670 (phone) | reference | made by the model step |
| BC7 mode 6 | ours, MIT (`src/tex_compress.c`) | 174 MiB (1 byte a texel) | 199 MiB | 43.4 dB (picture 4x: 42.4 to 48.2) | 13 s of CPU, 1.6 s on 16 threads |
| ASTC 4x4, fast | astcenc 5.7.1, Apache-2.0 | 172 MiB (PC), **174 MiB (phone)** | 202 MiB (phone) | 48.0 dB / 36.6 | 47 s of CPU (PC), 263 s one thread on the phone |
| ASTC 4x4, medium | astcenc | 172 MiB | the same | 48.5 dB / 37.0 | 135 s of CPU (not worth it) |
| ASTC 5x5, fast | astcenc | 110 MiB | 110 MiB | 42.9 dB | not adopted: the user asked for 4x4 |
| ASTC 6x6, fast | astcenc | 76 MiB | 76 MiB | 40.7 dB | idem; the option if a smaller pack is ever wanted |

(The PNGs on disk are already tight, so compressed blocks win little on disk: 5 % on the PC pack, 30 % on the phone's, whose PNG writer is
plainer. The wins are time and memory.) BC7 is written with mode 6 only, one line through colour-and-alpha space per 4x4 block, which
suits AI-upscaled art (smooth inside a block, alpha in the same block); an independent decoder (`texture2ddecoder`) reads our blocks to the
same PSNR as our own decoder, which is the check that the bit layout is right. The GPU features: `textureCompressionASTC_LDR` is true on the Adreno 512
(BC7 false there); desktop GPUs have BC and mostly not ASTC, so the PC pack is BC7 and the phone's ASTC. A pack is for one family: the
game skips the other kind with a line in the log; the Android tool turns BC7 files into ASTC.

**Before and after.**

| | before | after (PNG pack, background) | after (compressed, background) |
|---|---|---|---|
| Zenfone, launch to first picture | 28.2 s | 2.2 s | 2.2 s |
| Zenfone, pack fully in use | 28.2 s (blocks the start) | +8.6 s after the first picture (25 s of CPU) | +1.3 s (3.8 s of CPU) |
| Zenfone, game process, native heap / RSS | 710 / 804 MiB | 710 / ~800 MiB | **230 / 324 MiB** |
| Zenfone, pack on disk | 249.7 MiB | 249.7 MiB | 174.4 MiB (converted copy, 263 s one thread) |
| PC, 3 frames to done | 5.8 s, RSS 920 MiB | 0.35 s, 265 MiB (pack ready in 1.8 s) | 0.35 s, 313 MiB (pack ready in 0.14 s) |
| PC, pack in memory | 683 MiB | 683 MiB | 199 MiB |
| PC, 120 frames, max RSS | 916 MiB | 953 MiB | 418 MiB |
| PC, texture images alive (gameplay route) | n/a | 73.0 MiB | 28.0 MiB |

The phone's pack in the game's RAM is the part that mattered: a 2.8 GB phone with 1.1 GB available went from 804 MiB to 324 MiB of process memory.

## Why it stays off by default

The measure says Lanczos is the right filter, not that everyone wants it: it adds 2.6 MiB of memory per texture (a screen's
worth is 100 to 250 MiB; a phone has little), the picture changes a moment after a screen's first frames, and the best answer for
the same textures is the AI pack (which adds detail that no filter does and wins over this). It is there for who asks. The
option stays `off` until it is tried on screens of real use; a launcher default can follow.

Tests: `tests/test_tex_upscale.c` (synthetic: a flat colour stays flat, no halo on a translucent shape, the edge stays monotonic).
