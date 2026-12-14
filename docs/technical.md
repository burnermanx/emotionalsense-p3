# Technical notes

How the port works and how it is tested. For using it, see the [README](../README.md).

## How it works

```
your ISO ──► launcher ──► <data>/disc/PSP_GAME/…      (ISO9660 extraction)
                     ├──► <data>/module/eboot.elf     (pspdecrypt, GPL-3.0, separate process)
                     ├──► <data>/gen/djmax_*.c        (allegrexrecomp emit)
                     └──► <data>/game/EmotionalSense-P3-game  (kit compiler: zig on Linux, llvm-mingw on Windows; Linux also libEmotionalSense-P3-game.so, docs/shell.md)
```

| Piece | Where |
|---|---|
| Launcher entry point, CLI | [`launcher/es_main.py`](../launcher/es_main.py) |
| Window (Tk canvas), original theme, translations | [`launcher/es_gui.py`](../launcher/es_gui.py), [`es_theme.py`](../launcher/es_theme.py), [`locales/`](../launcher/locales) |
| Prepare (every step idempotent) and kit build | [`launcher/es_prepare.py`](../launcher/es_prepare.py), [`es_build.py`](../launcher/es_build.py) |
| Kit manifest / kit assembly / release guard | [`scripts/make_manifest.py`](../scripts/make_manifest.py), [`make_kit.py`](../scripts/make_kit.py), [`release_guard.py`](../scripts/release_guard.py) |
| Old whole-game pipeline (development only) | [`launcher/es_pipeline.py`](../launcher/es_pipeline.py), [`es_dev.py`](../launcher/es_dev.py) |
| Game host (`main`, or `es_game_run` in the Linux library) and the shell that loads it | [`game/host.c`](../game/host.c), [`shell/main.c`](../shell/main.c), [shell](shell.md) |
| Toolkit (submodule, pinned) | [`psprecomp/`](../psprecomp) |
| Technical notes | [`docs/`](.): anti-copy, video, audio, unlock table, diagnostics, [high frame rate](high-fps.md), [texture upscale](tex-upscale.md) |

### What the fork adds

The pinned submodule is our fork of `psprecomp`, and every change lives there
as a normal commit — there is no separate patch series to apply. `git -C
psprecomp log 5e2ca44..HEAD` lists them; the groups are:

| Group | Why |
|---|---|
| Recompiler | DJMAX's EBOOT keeps its 55 section headers but zeroes their names, so upstream found no `.text`, no import stubs and no module info. Names are recovered from `p_paddr`, the import table and section flags: **195 firmware imports, 5,638 functions, 86.5% of `.text`**. `.data` is a second `PT_LOAD` and must be loaded too, and the constructor heuristic must not run a pointer table in `.rodata`. A `jal` is no longer split from its delay slot when a `lui`+`addiu` constant happens to point at that slot — that bug kept the track, the notes and the HUD off screen. |
| HLE | sysmem, threadman, IoFileMgr and savedata; the raw `umd0:` sector device the disc check reads; GE stall addresses and texture formats; audio history and SasCore; the frame handoff seqlock. |
| Renderer | The Vulkan backend, dirty-rect uploads and write-back, `TEXFILTER` bilinear sampling in both backends, pixel-centre coverage in the software rasterizer, DXT endpoints as desktop 565. |
| Timing | The guest runs on a monotonic clock at the PSP's native 59.94 Hz; one audio device with per-channel rings and a shared prefill target; virtual time advances exactly for guest-timed sleeps; scene-relative input scripts. |
| Instrumentation | GE command/vertex census, GE trace by vblank range and file, screenshot lists, `EMOTIONALSENSE_SCRIPT`, clock and VRAM dumps, F9 census and F12 capture. |
| Platform | SDL2 window backend (upstream's is Win32-only) and the MinGW-w64 build. |

## Status

The whole pipeline runs: ISO → decrypted + relocated module → 91 C files →
native binary (about 22 s on a 16-thread machine).

The game boots through its opening videos and menus, and a song can be played
from the track select to the result screen. Gameplay runs at the PSP's native
59.94 Hz regardless of the monitor's refresh rate: the guest clock, vblank
interrupts and chart timing are all derived from one monotonic clock, and the
window presents completed frames at whatever rate the display allows.

What is known to work:

- **Timing** — the guest runs at the PSP's native 59.94 Hz (1.001 s per 60
  frames). The chart follows the clock, not the frame count.
- **Rendering** — menus, track panels, notes and HUD are drawn from the game's
  own display lists (software and Vulkan backends). The two backends agree to
  a fraction of a pixel, and the track/HUD regions match a PPSSPP reference
  capture within 21/255 per channel.
- **Audio** — one SDL2 device with nine per-channel rings; BGM, keysounds and
  menus share one clock and one prefill target.
- **Unlock** — the game starts with every chart, every collectible (DJ icons,
  crew, gear, notes, gallery images, videos) and the two gated modes, 4.2T and
  6.2T. Only bits and charts still locked in the save are touched, so anything
  already earned by playing keeps its state. The writes are made in RAM, but
  the game saves that RAM: the first time it writes the save (leaving the
  result screen of a finished song) the unlock goes into `SD.BIN`, and turning
  `EMOTIONALSENSE_UNLOCK=0` on afterwards does not lock it again. To keep the
  save as it is, back up `SD.BIN` first or run with `EMOTIONALSENSE_UNLOCK=0`
  from the start. `EMOTIONALSENSE_UNLOCK_ITEMS=0` leaves the collectibles
  locked (crews carry gameplay skills such as Anti Break) and follows the same
  rule: items already written to the save stay unlocked.
- **UMD** — the anti-piracy disc check reads a real sector through `umd0:` and
  passes (25 ms seek + 35 ms read, so the failure counter stops advancing).
- **Reference capture** — the track and HUD were compared against PPSSPP
  captures taken at the same game state (research scripts, not part of the repository).

Known bugs and recent findings, in priority order:

- **The opening used to run at 21.5 fps, not 59.94 (fixed).** The blocking audio
  output let the guest run 150 ms ahead of the host clock, so the video player
  believed it was late on every frame and stayed in recovery. The blocking call
  now returns when the block it submitted is due, and the crackle cushion moved
  to host latency (`EMOTIONALSENSE_AUDIO_LATENCY_MS`, default 70 ms). Against
  PPSSPP's headless debugger the opening now matches to 0.02 calls per frame
  (A 0.36, V 0.50, W 1.00, C 1.00). `EMOTIONALSENSE_AUDIO_AHEAD_MS` stays as an
  A/B override, default 0.
- **The mixer and BGM rates were 30% low (fixed).** The blocking output
  restarted its deadline whenever a call arrived after it, which is always, so
  every block lost the guest's work plus the baton handover: the 256-sample
  mixer fell from 172 to 120 blocks/s. Only a stall of more than one block
  restarts the grid now; the mixer is back to 172/s, `ch2` underruns are 0.4%
  and `ch8` 0.08% over a whole song.
- **The opening's recovery was a PTS step (fixed).** `sceMpegGetAvcAu` and
  `sceMpegGetAtracAu` handed every AU the timestamp of the last PES that had
  one, so the player's video clock sat still for 16 frames and its audio clock
  moved in 2–3 block steps; the difference crossed the 4-frame recovery
  threshold several times a second. Each AU now gets its own PTS (one period
  per AU, no per-step rounding). The opening matches PPSSPP from window 0
  (A 0.38/V 0.54/W 1.08/C 0.96), frame 1200 arrives at 20.58 s, and the movie
  channel is back on the exact grid (21.48 blocks/s).
- **The vblank interrupt is 59.94 Hz in the stable regime.** The long-frame
  windows show 60.1–60.9 Hz per window, but that is the frame's own duration,
  not a grid defect; the separate anchor was not applied.
- **The stream change still differs.** PPSSPP has three long frames between
  484 and 510, ours has one at 481 (~27 frames). The title lands at 4624 here
  and 4638 there. Round 37 measured ours with `EMOTIONALSENSE_TRACE_VBDT=430-560`: two long
  frames, 11 and 9 periods (183 and 150 ms), at vblanks ~476 and ~478, then the
  firmware-call rate goes from ~50 to ~460 per frame for the rest of the opening. In the
  first one the main thread is in the player's stop function (`0x7A7EC`): it
  `sceKernelWaitThreadEndCB`s the player's threads while `SetEventFlag(evf, 3)` (`0x7BD90`) is
  called once per frame, ten times; in the second the feeder thread polls
  `sceMpegRingbufferAvailableSize` / `Put` / `DelayThreadCB` ~100 times per frame
  (961 `Put` calls in 9 frames). The one-call-per-frame rhythm points to the thread
  wake-up latency of our scheduler (a thread woken by an event flag runs at the next
  vblank instead of at once), not to I/O (no async read is pending). **Round 44
  rejected that hypothesis** (`scripts/measure_opening_ppsspp.py` for PPSSPP, the traces above
  for ours): PPSSPP 1.20.4 has the same long frames at the same points, three
  in the stream change (83, 116 and 149 ms = 5, 7 and 9 periods, 21 in all; ours 11 + 9 = 20)
  and the two at ~300 (149 and 147 ms; ours 9.0 periods). Ours, traced: `0x7BD90` is the
  game's own vblank sub-interrupt handler (`RegisterSubIntrHandler(0x1E)`), so one
  `SetEventFlag` per frame is the vblank, not wake latency; the 11-period frame is the
  main thread in `WaitThreadEnd` while the player's audio thread loops four
  `sceAudioOutputPannedBlocking` calls of ~44 ms (the audio queue draining) before it
  exits; the 9-period frame is the video thread decoding 8 access units, each waiting
  for the next vblank flag (`evf 0x40012`). Wake latency measured in the trace: a thread
  woken by `ExitThread` or `SetEventFlag` runs 9-26 us later, never the next vblank.
  The scheduler was left alone.

`EMOTIONALSENSE_CLOCK=virtual` works: it no longer hangs, and it decodes the
opening (title at ~1875) and reaches gameplay with `scripts/screens.script`.
The guest clock advances 16.7 ms per vblank; the host runs faster than real
because virtual mode does not wait for wall time. Two runs can differ by ±5
frames because the scheduler is still host threads. The captured *image* can
still differ in scenes with moving
video (the song-select preview), because the capture reads VRAM before the
current frame is presented.

A song with no input ends in a game over after ~34 s: the life drains 7.2 per
BREAK and 14 BREAKs empty it. That is the game's own behaviour, and PPSSPP
does the same at the same instant. To see a whole song, hold the life up with
`EMOTIONALSENSE_POKE=0x088D12CC:0x42C80000`. That heap address went stale (heap
objects move; the 1.02 update moves them too): `EMOTIONALSENSE_POKE` and
`EMOTIONALSENSE_POLL` take a pointer path, `*0xC8B30+0*+0xC*+0x7FC` = the scene
machine's current scene, its judge object (+0xC), the life float (+0x7FC); `*PTR`
reads the word at PTR, `+off` adds, a later `*` reads again. Hold the life with
`EMOTIONALSENSE_POKE='*0xC8B30+0*+0xC*+0x7FC:0x42C80000'`.

The opening is **74.14 s** of video: 70.10 s of opening PSMF plus a 4.04 s logo,
measured from the file headers. It now runs at 59.94 frames per second. The
player decodes one 2048-sample ATRAC block every 2.78 frames, as PPSSPP does,
instead of one per frame; the earlier "~21.5 fps is the native rhythm" reading
was the player in permanent recovery. The song-select preview uses the same
player and has the same cadence.

The GE interpreter ignores texture-coordinate generation (`TMAPMODE` 0xC0, `TEXSHADELS` 0xC1, the
texture matrix 0x40/0x41), block transfer (0xB2-0xB5, 0xEB/0xEC/0xEE, `TRXKICK` 0xEA), stencil (0x24, 0xDC, 0xDD)
and the colour/alpha write masks (0xE8, 0xE9), and it does not sample mip levels, expand patches or follow the
bounding-box jump. **The game uses none of them** (round 37, `PSPRECOMP_GE_CENSUS=1`, 29 routes: the
`scripts/dump` routes (20), mission, results with notices, 4.2T/6.2T, full songs, effector, title exit): 13.5 million
display lists in 9 scenes (0-4, 6, 7, 9, 10), and in every run each of these commands arrives once or twice, in scene 0, with argument 0, from
the library's initial state (`sceGuInit`); `TRXKICK`, patches, `BJUMP` and `SIGNAL` never arrive at all. The only
non-zero ignored commands are also initial (0x16, 0x36 patch division, 0x9B cull face with culling never enabled,
0xD6/0xD7 depth range, 0xE2-0xE5 the dither matrix). Nothing was implemented for them: a render difference against
PPSSPP in these scenes is not caused by a missing GE command. Scenes no route reaches (5, 8, 11 and above) were not
visited.

`--internal-scale N|auto` (or `EMOTIONALSENSE_INTERNAL_SCALE`) draws into a
`480N x 272N` target instead of 480x272 and presents that, so the geometry is
rasterised at N times the resolution. The default is `auto`: the smallest
scale that covers the window height, which is 4 in a 1080p full-screen window
and 1 when there is no window (headless runs are unaffected). The game samples its textures 1:1 with
nearest filtering, so on its own this only sharpens edges that the GE draws as
geometry; the extra detail comes from the texture work in the next sections.
The software renderer stays at 1x. At 4x the renderer still runs at ~150
frames per second headless, so 60 fps is not at risk. The window follows the
internal scale when `--scale` is not given, and never grows past the usable
screen height, so ask for `--scale N` next to `--internal-scale N` to get an
exact 1:1 window.

Round 42b: the auto scale reads the size the window ends up with, not the 960x544 it is created at: a window that starts full
screen (and the gamescope case) uses the output's size (`psp_window_output_size`), so 1080p is 4x from the first frame. It is
computed once at the start; a later resize rescales the picture, not the renderer. `--internal-scale native` makes the resident
frame exactly the size of the picture on screen (`psp_render_native_w/h`, the output fitted to 480:272, e.g. 1906x1080 on
2560x1080, 3.971x): there is no scaling left, so it is the sharpest option (measured in `docs/high-fps.md`, "Round 42b"). The
vertices already reach the target through the clip space, so only the scissors (`vk_scale_rect`, rounded to the nearest pixel)
and the overlay rectangles needed the fractional factor; the overlays (exit dialog, speed pills and label) take `s = w / 480` as
a float. Subpixel lane positions, the high fps journal and its scissors, the aspect fit of the present chain all work as they did.
It works on the Vulkan direct present only (the copy path, the software renderer and Android use the whole number above), AA is
off with it, and the frame does not follow a later window resize.

Round 40 raises the scale to 8 on PC (auto = the screen height over 272, rounded up: 1440p is 6x, 4K is 8x; Android keeps 4).
`--present-filter sharp|nearest|linear` (`EMOTIONALSENSE_PRESENT_FILTER`) chooses how the frame reaches the window. `sharp`, the
default, is sharp bilinear: when the window is not an exact multiple of the frame and at least twice its size, the frame is
first zoomed by the next whole number with nearest and then scaled linear to the final size, so edges are crisp and every
source pixel gets the same width to within a screen pixel; below 2x it is plain linear, at an exact multiple plain nearest.
In the direct present this is `vkCmdBlitImage` through a scratch image (`vk_present_impl.h`, `dp_scr_blit`); in the copy path
SDL draws the frame into a middle texture with nearest and then onto the window with linear (`window.c`, `show_frame`).
`--aa off|ssaa2|ssaa4` (`EMOTIONALSENSE_AA`) is supersampling: the host draws at output scale x factor (capped at the maximum
scale; a factor that does not fit is halved) and the presenter reduces it straight to the window rectangle (round 40b): box halvings (a 2:1 linear blit is exactly a 2x2 box)
only while the half still covers the rectangle, then one linear blit to the exact size, never a reduction below the window
followed by an enlargement (that was the blur of round 40). The copy path does the same on the CPU in `vk_frame`, reducing
only while the result stays at least the window picture size (`psp_present_out_w/h`, set by `show_frame`); captures get that
frame. The gain exists only when the drawn size is above the window picture: at 1x + ssaa2 on a window of 2x or more the
drawn 960x544 is just scaled up, as sharp as a plain 2x render. The software renderer ignores the anti-aliasing (it draws at 1x).

`--tex-filter nearest|linear|auto` overrides the game's own TEXFILTER bit
(`EMOTIONALSENSE_TEX_FILTER` sets the same thing). `auto` is the default and
does what the GE was told to do, with one exception: at 2x and above the
decoded video is sampled bilinear, because it is a 480x272 frame stretched
over the whole screen and nearest turns it into visible blocks. `linear`
smooths everything and is the better-looking choice for the art too. Whole-pixel window scaling is used
only when the window is an exact multiple of the frame, so a 1088-tall 4x
frame on a 1080p screen is scaled by aspect instead of losing its bottom rows.

Bilinear in the Vulkan fragment shader (`psprecomp/shaders/psp.frag`) has two paths. At 1x it is spelled out with
`texelFetch` (four taps, wrap per axis, per-channel rounding) so it matches the software renderer byte for byte. Above 1x
the software renderer cannot be the reference (it only draws 1x), so the shader uses the sampler (`texture()` on a LINEAR,
REPEAT sampler; clamp is done by pulling the coordinate to the centres of the edge texels, repeat is the sampler's, equal to
`& (w-1)` for power-of-two sizes). The result differs from the manual path by rounding only (the sampler's weights have 8
fractional bits); it saved ~2 ms of GPU time per frame on an Adreno 512 at 2x. `EMOTIONALSENSE_VK_HW_LINEAR=0` keeps the manual
path at any scale.

### The baton and thread wakeups (round 38)

Guest threads are host threads, and the CPU is handed between them by a baton (`psprecomp/src/hle/threadman.c`): whoever
holds it runs recompiled code, a thread that blocks gives it away and takes it back when woken. A report from an Android phone
(not holding 60 fps, crackling audio, neither fixed by the internal resolution or a bigger audio buffer) pointed at the
scheduler, and the first hypothesis was a thundering herd on the baton's single condition variable (every handover a
`broadcast`). The performance log (`EMOTIONALSENSE_PERF`, `docs/diagnostics.md`) refuted it: on the PC `baton_wake/s` is 0, the
baton is never contended. The roughly 8,900 handovers a second, every one a park that ended by its own timeout, are the game's
own polling: the stream feeder (`sceMpegRingbufferAvailableSize` / `Put` / `sceKernelDelayThreadCB(100)`) about 6,000 a second,
the host's main loop (the game hooks run between guest slices, one 400 us tick each) about 2,100, the sound threads the rest.

The baton's wake-ups were tried both ways. The default keeps the original behaviour (one condition, every event a
broadcast) and only skips a broadcast when nobody is asleep, which cannot change who runs. `EMOTIONALSENSE_BATON=targeted` is the
experiment: acquirers and handover waiters on separate conditions, one acquirer signalled per release. It is not the default,
because it removed no handover (the baton is never contended) and it changed which thread gets the CPU next: in the
virtual-clock speed check (`scripts/check_scripts.sh`, `speed in px/s`) the host's life hold ran 1.3 times per vblank instead of 2,
the song ended in a game over and the check found no moving lanes (reproduced with both binaries side by side). The window
thread's presenter used to poll for a new frame every millisecond; it now sleeps until a frame is published (8 ms cap for
its other flags). That alone is about 7 % fewer kernel context switches on the PC (11,278 to 10,472 a second); the handover count
does not move, because the polling is the game's.

`EMOTIONALSENSE_MIN_DELAY_US` and `EMOTIONALSENSE_HOST_TICK_US` (off by default) trade polling rate for wakeups: with `1000` for
both the same run does about 2,350 handovers a second and 3,700 kernel switches (a quarter and a third of the default), at the
same 59.94 vblank/s. They change timing the guest can observe (a 100 us delay lasts 1 ms), so they are an option for a device
that needs them, not a default. On Android `src/platform.c` also raises the guest threads' priority, sets a 1 ns timer slack,
opens an ADPF performance-hint session (API 33+) and can pin guest threads to the big cores (`EMOTIONALSENSE_PIN`); none of that
can be proved without the device, and each decision is logged.

### Preemption at loop back-edges (round 38h)

The baton above hands the CPU over only inside firmware calls. The PSP's kernel is preemptive by priority, and the game relies on it:
the sound threads (priority 18) interrupt the thread that loads a song (`user_main`, 64). With the baton, loading held the CPU for
100 to 330 ms at a time on a PC (the longest hold in the performance log, `hold_max_ms`), the audio ring (70 ms) ran dry, and a phone
that needs two to three times as long cut the music 14 times in 15 s of transitions.

The recompiler marks every backward branch (`b`, `bne`, likely branches, `j` to an earlier address in the same function) with
`PSP_LOOP`, which in a normal build is `if (psp_preempt_req) psp_preempt_point();`: a load and a branch (not measurable in the
`gameplay_fast` route). `psp_preempt_req` is raised by the *waiter*, not by a watcher thread: a thread that wants the CPU (blocked in
`baton_acquire`, in a park's handover wait, or started and never run) waits with a timeout of `EMOTIONALSENSE_PREEMPT_US` (3 ms) and,
when its priority is strictly better than the owner's and the owner has held the baton for that long, sets the flag. The owner's
`psp_preempt_point()` clears it, checks again that a better waiter exists, saves its registers like a park does, frees the baton, waits
until the baton is free and no better thread wants it, and takes it back. The waiting thread has to be timed, always: a park that takes
the baton back does not wake the sleepers, so the owner can change under them. (The first version slept untimed in the handover wait
and requests arrived 20 ms late, the handover cap.)

Rules that keep it safe: only strictly better priority preempts (same priority does not); the boot thread (the host's own loop) neither
preempts nor is preempted; no preemption with interrupts masked (`sceKernelCpuSuspendIntr`), while a callback or an interrupt handler
runs, or inside any host-to-guest call but the thread's own entry (`psp_host_call_depth() > 1`, the firmware call is half-way in
those); never with `EMOTIONALSENSE_CLOCK=virtual`, so the deterministic tests are the same program as before. The longest holds that
remain are firmware calls (an HLE call is never interrupted) and the boot sequence.

Measured on a PC (Ryzen, real clock, `gameplay_fast`, `EMOTIONALSENSE_PERF=1`, the dummy audio driver, which does consume in real time):
audio underruns over the run 2 to 3 without it (3 runs), 0 with it (3 runs); with the Vulkan renderer 4 and 0; `hold_max_ms` after the
boot sequence 130 ms without, 12 to 15 ms with; 30 to 40 preemptions a second in the transitions, 0 in play. The save is the same, and
with the virtual clock the 250/300/500/600 captures are byte-identical to the build without it. The loading itself takes as long or a
frame longer (the longest frame of a transition 333 ms, in two runs 400 ms): the sound threads now use part of the time the loader had.

Preemption cannot reach host code inside a firmware call, and the longest of those was the GE: a display list runs inside
`sceGeListEnQueue`/`sceGeListUpdateStallAddr`, and on a phone at 2x a title screen's lists took 50 to 60 ms with the CPU held, which
broke up the menu music. The GE of the PSP runs beside its CPU, so the list now runs without the CPU
(`psp_threadman_host_work_begin`/`end`, threadman.c): the caller stays inside its call while the other guest threads run, and a
GE lock (ge.c, also taken by `sceDisplaySetFrameBuf` around the present) keeps a second caller out of the GE and the renderer until
it is done. The work reads no guest registers, and the lock is never held while waiting for the CPU, so there is no deadlock.
File reads are the same case (`sceIoRead`/`sceIoReadAsync` read synchronously; a song's data took up to 80 ms on the phone): the
read runs without the CPU under an IO lock that every use of an open file's position takes (iofilemgr.c), and the data is copied
into guest memory once the CPU is back. Kept off under the virtual clock and inside callbacks, interrupt handlers and nested host
calls; `EMOTIONALSENSE_HOST_WORK=0` restores the old behaviour.

The GE then went one step further and became asynchronous, as on the PSP: a GE thread (ge.c) runs the display lists
while the game keeps going. `sceGeListEnQueue` queues a list and `sceGeListUpdateStallAddr` moves its stall, and both return
at once; the thread runs the oldest unfinished list up to its stall (a stalled list holds the later ones back, as the
hardware does), so the game builds the next commands while the previous ones are translated, on another core.
`sceGeDrawSync`, `sceGeListSync` and the present in `sceDisplaySetFrameBuf` wait until the GE has run every command it has
(`psp_ge_drain`), with the guest CPU given away. The queue has its own lock; the GE state and the renderer stay under the
GE lock. The slot of a finished list is freed by whoever ran it, under the queue lock, never inside the list itself.
Synchronous under the virtual clock and with `EMOTIONALSENSE_GE_ASYNC=0`.

### Texture hash cache and write tracking

The Vulkan renderer keys its texture cache (and the dump and the pack) by a hash of every byte of the texture. A draw asks
for it again each time, and the gameplay screen draws about 130 times a frame, most of them with the 512x512 video texture
(1 MiB, held across the end of VRAM): 25 GB hashed in 1,700 frames, a third of the guest thread's time on a phone. The value is
now cached per (address, format, width, height, swizzle) together with a *stamp* from `psp_mem_stamp(addr, len)`
(`psprecomp/src/mem.c`): the memory layer keeps a write counter for every 4 KB page somebody has stamped, and the stamp is the
sum of the counters of the range's pages. An entry is valid while the stamp is the one it was filled with; the cache is 64 sets
of 4 ways. The counters see every guest store (`psp_write8/16/32`, `psp_mem_write_block`) and the host writers that go through
a pointer from `psp_mem_ptr`, which call `psp_mem_note_write` (memset/memcpy HLE, save-data read, ATRAC and MPEG audio output,
`sceMpegAvcCsc`, the allocator's zeroing, the renderer's framebuffer and depth write-back). **A new host writer that uses
`psp_mem_ptr` must call `psp_mem_note_write`**, or a texture written that way can be drawn stale.
`EMOTIONALSENSE_TEX_HASH_CHECK=1` hashes again on every hit and logs `tex-hash-check: hits=... stale=...` (0 stale in every
route tried); `EMOTIONALSENSE_TEX_HASH_CACHE=0` turns the cache off.

### Framebuffer staging (Vulkan, 1x)

At 1x every batch copies the guest framebuffer (and depth buffer) into host-visible staging buffers, draws, copies the result
back and writes it to guest memory, one batch per frame, always the whole 480x272. Measured on a PC: 783 KB up and 783 KB back
per frame. On a phone the `memcpy` of these copies was a third of the guest thread (Snapdragon 636).
- Memory: the staging the CPU reads (colour, depth) takes `HOST_VISIBLE|HOST_CACHED` even without `HOST_COHERENT`; then every CPU
  read is preceded by `vkInvalidateMappedMemoryRanges` and every CPU write followed by `vkFlushMappedMemoryRanges`, over the
  rows touched, rounded to 256 bytes (the largest `nonCoherentAtomSize` the spec allows). Vertex and texture staging stay coherent.
- Upload skip: after a write-back the renderer records (address, stride, rectangle, `psp_mem_stamp` of the range) for the staging
  slot that holds it. The guest double-buffers, so there are two colour slots, one per target. A later batch on the same target
  and rectangle whose stamp has not changed (the guest wrote nothing to those pages) uses the slot as it is. Colour only in 8888:
  for 16-bit formats the staging keeps the unquantized GPU colour and the guest the packed one, so the old upload re-expands the
  guest value. Depth is 16 bits both ways and is skipped the same way. The write-back itself is not skipped: the window and any
  guest read still need the frame in guest memory, and nothing tells us when the guest reads it.
- `EMOTIONALSENSE_UPLOAD_CHECK=1` verifies each skip against guest memory (none differed in gameplay, menus, freestyle, lounge,
  mode 6.2T); the perf log (`vk flush/s`, `up_MB/s`, `up_skip/s`, `rb_MB/s`) shows the traffic.

### Direct present (Vulkan, round 38d)

Until round 38 the frame went GPU -> host memory -> `g_snap` -> SDL texture -> GPU, at every scale. On a phone the first hop
is the cost: reading memory the GPU wrote is about 100 MB/s on an Adreno 512 (the 1x write-back, 30 MB/s, took 40 % of a core;
the scaled frame's read-back at 2x the same again). The direct present removes it: `src/vk_present_impl.h`, included by
`render_vulkan.c`; the window side is `window.c` (`present_direct`).
- **Choice.** `psp_render_direct_wanted()`: the renderer is Vulkan and `EMOTIONALSENSE_VK_PRESENT` is `direct` (the default on
  Android) or unset on Android; `copy` (the default elsewhere) is the old path, byte for byte. If true, the SDL window is created
  with `SDL_WINDOW_VULKAN` (an ordinary window if SDL cannot), and the SDL renderer is not created. `vk_init` then asks the window
  for the instance extensions, makes a throw-away surface to pick a graphics queue family that can present, enables
  `VK_KHR_swapchain`, and tells the window the result (`psp_window_direct_state`: 1 swapchain path, -1 not). On -1 the presenter
  creates the SDL renderer on that window (SDL turns it into an ordinary one) and everything is as before; the reason is in
  `renderer.log` ("direct present: ..."). `EMOTIONALSENSE_VK_PRESENT_FAIL=1` fakes a failure to test that.
- **Frame.** At `sceDisplaySetFrameBuf` the guest thread flushes the batch and queues a GPU copy of the colour target into one
  "front" image (`dp_publish_front`); `display.c` only bumps the snapshot sequence and wakes the presenter (no `g_snap` copy,
  unless `EMOTIONALSENSE_TRACE_FPS` needs the pixels). The presenter (the window's own thread) acquires a swapchain image,
  clears it if the picture does not fill it, blits the front image into it (nearest; whole multiples when the window is one,
  else the aspect kept, black bars), draws the overlay layer if there is one, and presents. FIFO unless `EMOTIONALSENSE_VSYNC=0`
  (then MAILBOX or IMMEDIATE when offered). The surface formats taken are UNORM (a blit into an sRGB image would encode twice).
  Identity pre-transform: where the display is rotated against the app, the compositor turns the image (not pre-rotated yet).
- **Queue.** One queue, so `g_q_lock` guards every submit and present; order on the queue is submission order, which is what keeps
  a single front image consistent (a blit submitted after a publish sees that frame; the next publish waits for the blit by a
  transfer-stage dependency). The presenter's acquire, present and vsync wait are outside the lock; the guest thread never
  waits for the presenter. `g_dp_lock` keeps a whole presented frame apart from `vk_shutdown` and from the Android suspend.
- **Resident frame.** With the direct present the colour target is the only copy of the frame at every scale (as at 2x and up):
  the 1x upload of the guest framebuffer and depth buffer and the write-back to guest VRAM are off (`RESIDENT` in the code). A
  capture (`EMOTIONALSENSE_SHOT`, `--capture`, F12) or `TRACE_FPS` reads the frame back on demand (`vk_frame`).
  The frame shown is the one just completed, the copy path shows the one before it (see below).
- **Frames in flight.** With the direct present `vk_flush` records, submits and goes on (`g_nfl` = 3 slots; `EMOTIONALSENSE_VK_INFLIGHT=0`
  restores the old wait, `=2` uses two). Slot `k = seq % 3` owns a command buffer, a fence, an occlusion query, a third of the vertex
  buffer and a third of the texture staging (12 MB each); the guest waits for a slot's fence (`fl_retire`) only when it is about to
  fill that slot again, three submits later, and that wait is what `gpu_wait_ms/s` counts. The pixel count is read then, without the
  wait bit (it is a diagnostic). What is shared and how it is kept right: the colour and depth targets persist, so every batch starts
  with a memory barrier (colour/depth writes and the publish copy's transfer read, before this batch's attachment accesses); a texture
  image re-uploaded while an earlier batch may still sample it gets a fragment-shader to transfer execution dependency in the upload
  barrier (one queue, so the order of submission is the order of execution); an image is destroyed (a texture slot reused with another
  size) only after `fl_retire(gpu_seq)`, `gpu_seq` being the last submit that used it. Anything that reads on the CPU (`vk_copy_frame`:
  captures, `TRACE_FPS`, the non-direct path after a lost surface) retires every pending submit first. Without the direct present
  there is one slot and each submit is retired at once, as before (the PC default does not change).
- **Overlay.** The host overlay (exit dialog, speed label) draws into a CPU buffer. Drawn over black and again over white it
  gives colour x coverage and the coverage, i.e. premultiplied RGBA; that is uploaded to an overlay texture only when it differs
  from the last one and drawn over the picture with one textured quad (blend ONE, ONE_MINUS_SRC_ALPHA; shaders
  `shaders/present.vert|frag`, regenerate with `shaders/gen_shaders.py`). The one overlay that reads the frame it patches (the
  speed list's pill and badge, scene 2, and the pause in scene 3: `es_speed_ui_needs_frame`) makes the presenter read the front
  image back for that frame, patch it on the CPU and draw it opaque, for as long as that screen is up (`ov_rb/s` in the performance
  log); everything else stays on the GPU. Since round 38f the overlay also says *where* it reads (`psp_window_set_overlay_rects`;
  the game's `es_speed_ui_rects`: the pill's scan row and patch, the badge, the pause pill, and the label's rectangle when it is
  up; the exit dialog dims everything, so then it is the whole frame): only those rectangles are copied from the front image
  (a buffer laid out like the whole image, filled where asked), patched, forced opaque, and uploaded row by row where they changed;
  the layer is transparent (alpha 0) elsewhere. At 2x that is a few KB a frame instead of the 2 MB frame read, the 2 MB
  `memcpy` and the 4 MB of `memcmp`. A new set of rectangles replaces the whole layer once. The picture is byte-identical to the
  whole-frame path (swapchain captures compared, 1x and 2x). The overlay must not read or write outside its rectangles.
- **GPU timestamps (round 38f, `EMOTIONALSENSE_PERF=1` only).** Where the device has `timestampValidBits` for the queue family, the
  batches (start / end of the texture uploads / end of the render pass), the publish copy, and the presenter's blit and overlay
  pass write timestamp queries, read once the fence has signalled (no wait bit) and shown as `gpu_ms/frame` in the performance log.
  Stamps are written at BOTTOM_OF_PIPE; the first of a batch can include the tail of the previous submit, so `upload` is
  approximate and the sum is the reliable figure. `pub_wait_ms/s` is the guest thread waiting for the previous publish copy.
  Candidates not done (unmeasured on the phone): the depth attachment is loaded and stored by every batch (dropping it needs
  `VK_EXT_load_store_op_none` or knowing the depth is dead); the presenter clears the whole swapchain image before the blit when
  there are bars (the phone's 2160x1080 is not a multiple of 960x544), where one render pass with a clear and a sampled quad
  would do it in one pass; two publish slots would let the guest run a frame further ahead of the GPU (pub_wait_ms/s says if it
  matters).
- **Android lifecycle.** On `SDL_APP_WILLENTERBACKGROUND` the presenter gives up the swapchain and the surface (the window goes
  away with the activity); on return it makes new ones. `VK_ERROR_OUT_OF_DATE_KHR` and size changes recreate the swapchain.
- **Test aids.** `EMOTIONALSENSE_VK_PRESENT_SHOT=<file.ppm>:<vblank>` (or `<prefix>:<v>,<v>,...` for `<prefix>_<v>.ppm`) writes the
  swapchain image of that frame, cut to the picture: it is what the window shows. Measured on a PC (Vulkan, NVIDIA, Wayland):
  at 2x the captures of the copy path and the direct path are identical at every vblank tried; at 1x the direct path shows frame
  V where the copy path shows V-1 at the same vblank count (the copy path snapshots the previous front buffer), and the images
  are byte-identical when compared that way; the swapchain image equals the capture of the same frame; the GPU-composed exit
  dialog differs from the CPU-composed one by 1 in at most 12 pixels (rounding).

### Texture dump

`EMOTIONALSENSE_TEX_DUMP=<dir>` writes every texture the game repeats, once, as
`<key>.png` plus an `index.txt` with the address, format, size and scene of
each. The key is content, CLUT, format and size, never the address, so the same
art lands in the same file on another screen or another run.

Textures generated per frame (text, counters) never repeat with the same key
and are skipped; video is converted into VRAM and skipped by address. A texture
is written on its third frame, so a static one appears and a per-frame one does
not.

The routes in `scripts/dump/` (listed in `scripts/dump/routes.txt`) walk the game through its menus,
every FreeStyle list, the studio and gameplay in each style; each one is run with
`EMOTIONALSENSE_TEX_DUMP=<dir>` and `EMOTIONALSENSE_SCRIPT=@scripts/dump/<name>.script` on a copy of a
data folder, and the dumps are merged by `launcher/es_texpack.py` (`merge_dump`).

The routes run side by side, up to `cpu_count / 4` game processes (at most 4; `ES_DUMP_JOBS=<n>` overrides, 1 = one after the other), each
on its own scratch copy of the save and its own output folder, so the whole dump of an RTX 3060 / 16-thread PC went from 125 s to 37 s with the
same textures (round 41e). The runs are already faster than real time (`EMOTIONALSENSE_CLOCK=virtual`, dummy audio and video: about 1000
guest frames/s on that PC). On the Zenfone they are not: about 55 frames/s, and the CPU is idle for half of it: `simpleperf --trace-offcpu`
shows the game's threads parked in `baton_wait_free_locked`, that is, the cost is the thousands of guest-thread handovers a second
(`switches/s` of the performance log), not the renderer. Skipping the frame read-back and the window present of a textures-only run
(tried as `EMOTIONALSENSE_NO_FRAMES`) removed the presenter thread's work (half of the profile) but not a second of wall time
(59 s for 3000 frames either way), and it made a route hang now and then, so it was not adopted. Routes that add no texture the others lack
(boot, modes, menu, c4t/c6t/e32/n42 playing) could be dropped, but the key set of the *same* route changes by 1 to 36 textures from run to run
(the game is not deterministic enough), so a shorter list is only identical to the full one within that noise.

### Texture pack

`<data>/textures/<key>.png` replaces a texture at upload, at any integer
multiple of its original size. Same key as the dump, so a pack is just a dump
directory with the files upscaled — no index and no manifest, and a file that
is not there means "keep the original". `EMOTIONALSENSE_TEX_PACK=<dir>` points
at a pack somewhere else.

The UVs stay in original texels: the vertices are scaled as they are emitted
and the shader sees the pack's size, so wrapping and clamping keep working.
**Loading (round 41g).** The pack is read by helper threads (`EMOTIONALSENSE_PACK_THREADS`, default 3, nice +10 on Linux and Android) while
the game already runs on the original textures: before this the whole pack was decoded on one thread before the first frame, 28 s
on the Zenfone, 5.7 s on a PC. A pack texture is used by the first batch that asks for it after its file is ready (the cache entry of the original
is not a hit once the pack version exists: entries carry the source they were made from); a lookup of a file that is not ready answers "keep
the original", moves that file to the front of the queue, and never waits. Decoding on first use on the render thread stays off the table
(it underran the audio, measured at vblank 2067). During a song (scene 3) a file that became ready in that same scene is held until the next
one, so nothing changes in the middle of a song (`lookups held back` in the log). `EMOTIONALSENSE_PACK_SYNC=1` brings the old wait back
for measuring. `EMOTIONALSENSE_TEX_PACK_MAX=<MiB>` (default 1024) caps what the pack keeps in memory; past it the game keeps the original art
and says so once.

**Compressed files (round 41g).** A pack texture is `<key>.png` or `<key>.estx`: 16 bytes of header (`ESTX`, format, width, height) and the
4x4 blocks the GPU samples as they are (`psprecomp/include/psprecomp/tex_compress.h`). Loading one is a read and a copy; the image lives on
the GPU as `VK_FORMAT_BC7_UNORM_BLOCK` (desktop: `textureCompressionBC`) or `VK_FORMAT_ASTC_4x4_UNORM_BLOCK` (phones: `textureCompressionASTC_LDR`;
Adreno 512 has it, no BC7), a quarter of the RGBA8 memory in RAM and on the GPU, and a pack that did not fit a staging slot as RGBA (a
2048x2048 is 16 MiB, the slot 12) fits as blocks. A file the GPU cannot sample is skipped with a line in the log and the original stays; a key with both
files uses the `.estx`. The textures the button rules repaint (`k_glyph_rules`) stay PNG: the repaint works on RGBA texels. The game writes their
keys to `<data>/glyph_keys.txt` for the converters that are not the game itself. Encoders: BC7 is ours (`src/tex_compress.c`, mode 6 only: one line
through colour-and-alpha space per block, 7+1-bit endpoints, 4-bit indices, two rounds of least squares; no third-party code), used by
`EmotionalSense-P3-game --compress-textures <dir>` (PC launcher: after every pack build and for the "convert" action); ASTC is ARM's astcenc 5.7.1
(Apache-2.0, fetched with a pinned sha256 by `scripts/android_build_texup.sh`, fast preset) inside `libes_texup.so`, which writes `.estx` straight
from the model's output (`--astc`) and converts a pack in place (`--compress`). `EMOTIONALSENSE_TEX_COMPRESSED=0` refuses both formats. Packs
of PNG files keep working; they are converted by the next build/queue run or by the launcher's convert action (PC: Options row, `--build-textures`;
Android: the Textures tab button), never behind the player's back. A pack made for one GPU family does not carry over to the other (BC7 to a phone,
ASTC to a desktop): the game says so in the log and uses the original; make the pack again there, or keep PNG.

**RecompLauncher.** `recomplauncher.json` has the Video settings "AI texture pack" (`texpack`) and "AI pack quality" (`texpack_model`: `avideo4`
or `dat2`) and an optional, off-by-default tick on the setup screen, "Build the AI texture pack" (`prepare.options`, `args: ["--build-textures"]`,
with the Real-ESRGAN licence link). The manifest cannot run a program after setup, so the pack is built by the same `--prepare` call:
`--prepare --build-textures` prepares first and then builds the pack (with `--progress-lines` the preparation fills the first half of the bar
and the pack the second); the pack is not part of `done`, so a failed or skipped pack never blocks play. The quality chosen in Settings
is the one built. `launcher/tests/test_recomplauncher.py` checks the values, the tick and its arguments against the launcher.

**Built by the launcher (v0.3).** Options row "AI high-res textures" (and `--build-textures`;
`launcher/es_texpack.py`), with the row "AI texture quality" choosing the model (`texpack_model` in `launcher.json`):

- **Standard, `avideo4` (default, any Vulkan GPU).** Real-ESRGAN's `realesr-animevideov3` (the small SRVGGNet "Compact" model,
  BSD-3-Clause) through the official `realesrgan-ncnn-vulkan` release (`v0.2.5.0`, `realesrgan-ncnn-vulkan-20220424-<ubuntu|windows>.zip`,
  45 MB, pinned URL and sha256, unpacked into `<data>/tools/realesrgan`). Every texture goes through the one model
  (`texpack/make_tex_pack.py --profile avideo4`): 286 textures in about 100 s on an RTX 3060, 203 MiB. No ONNX Runtime, no 48 MB model.
- **Maximum, `dat2`.** What this section described before: waifu2x-ncnn-vulkan (illustrations), the ONNX Runtime wheel (unpacked into
  `<data>/tools/ort`; `ES_ORT_PATH` points at your own onnxruntime instead) and the TextureDAT2 ONNX model from its author's release
  (CC BY 4.0, used unmodified), in the per-class profile below. ONNX Runtime uses CUDA when Linux has CUDA 13 and cuDNN 9 installed (the
  `onnxruntime-gpu` wheel does not carry them; since 1.27 the PyPI wheel is built for CUDA 13.0, CUDA 12 does not work with it; with an
  NVIDIA driver but no CUDA 13 the log and the confirmation screen say so), DirectML on Windows (pinned, **not measured**: it needs a
  Windows machine with a GPU), else the processor; the screen warns that the processor takes about an hour (58 minutes measured on 16 threads).

TextureDAT2 cannot go through ncnn (its window attention needs 5-6 dimensional tensors, ncnn has 4), which is why it keeps its own
runtime. A pack is made with one model: the `.es-complete` marker records `"model"`, a different choice in Options rebuilds the pack
(the dump is kept, only the upscaling is redone), and the queue below is upscaled with the pack's own model. The reflected 8 px
border around every texture (cropped after) is in the avideo4 profile too: `realesrgan-ncnn-vulkan` alone turns a texture of 8 px or less
in one side (the plain 1x1, 4x4, 64x8 fills) into black. Study and numbers: [`tex-upscale.md`](tex-upscale.md).

The packages contain only the code
(`texpack/`, `scripts/dump/`); the pack is always built on the player's machine and `release_guard` refuses
`textures/`, `textures-dump/` (and `textures-dump-<edition>/`) and `texqueue/`. Packs made by hand (`<data>/textures/` or `texture_pack` in
`launcher.json`) work normally. What it does: it walks the game along the routes in
`scripts/dump/` (menus, option, lounge, all five FreeStyle lists, studio, gameplay in each style, the
result screens) on a scratch copy of the data -- with a throwaway profile registered in the scratch when
the player has no save yet (`scripts/dump/profile.script`) -- merges the dumps and runs
`texpack/make_tex_pack.py` (profile `avideo4`, or for Maximum the **default profile**, which treats each texture class with its own
method (worked out on the player's machine by `texpack/classify_textures.py` from the dump and kept in `<data>/tex_classes.txt`; no list of the game's keys ships; an optional `<data>/tex_class_overrides.txt` holds the player's own exceptions)):

**One pack for every edition (round 51d).** `<data>/textures` and `<data>/texqueue` sit in the data root whatever the edition (the
game of an edition runs on `<data>/editions/<key>`, but the launcher hands it the pack with `EMOTIONALSENSE_TEX_PACK` and
`EMOTIONALSENSE_TEX_QUEUE`), and a key is the hash of the texture's bytes, so a texture two editions share is one file. The dump is
made with the game of the edition the player has (the one on screen, or the last played; `--build-textures --edition <key>`): the
scratch folder is laid out like the player's (`--data <scratch> --edition <key>`, an update edition with its base's disc linked where
the host looks for it), every route is `scripts/dump/<route>.script` or, where it does not reach the right screen in that edition,
`<route>_<edition>.script`, and a route's `.poke` holds KR 1.00's scene machine pointer, which the launcher swaps for the edition's
(`es_texpack.APP_PTR`, checked against `game/editions/*.h` by a test). A pack made with one edition is used by all: what another
edition draws that the pack lacks goes to the queue and is upscaled later like any new texture. The button-rule textures stay PNG in
every edition (`glyph_keys.txt` of each edition's folder; the union is passed to the converter, `EMOTIONALSENSE_KEEP_PNG`, because
each edition's rules have their own keys). The dump of a non-KR edition is `textures-dump-<edition>/`.

**Growing cache.** With the pack on, the game runs with `EMOTIONALSENSE_TEX_QUEUE=<data>/texqueue`: every
texture it uses that has no file in the pack (and none in the queue yet) is written there once, by the same
rule as the dump (seen in three batches, outside VRAM video, so text and counters stay out). The Options row
then reads "On (N new, press to process)"; processing (`--build-textures` does the same when the pack exists)
upscales the queue with the pack's own model (the same classes and methods for Maximum) into the pack and empties it, and the next run loads
them from disk. Until then the game uses `--tex-upscale` (Lanczos) or the original. Nothing leaves the machine.

**Growing while you play (round 56).** With the option `texpack_auto` on (default; `--texpack-auto on|off`, `EMOTIONALSENSE_TEXPACK_AUTO`, the
Textures tab), the launcher (window and `--run`, which RecompLauncher uses) starts `es_texpack.AutoUpscaler` beside the game: a low priority
thread (nice 19, BELOW_NORMAL on Windows, `realesrgan-ncnn-vulkan` with `-j 1:1:1 -t 128` started the same way) that 30 s after the game starts, and then
every 30 s, takes up to 8 files of `texqueue/` that the game finished writing (3 s old), upscales them into `<data>/texstage`, compresses them
there (BC7, `compress_pack(folder=)`), renames them into `textures/` (an atomic rename: the game never sees half a file) and rewrites
`textures/.added` (a counter). It never removes the pack's `.es-complete`, never downloads (no tools on disk or a pack made with Maximum: it does
nothing and says so in the log), stops after three failed batches in a row, and when the game ends the batch in hand finishes (`--run`; the window
lets it finish in the background) and what is left stays queued. The game checks `.added` at every scene change that is not a song (`pack_check_added`
in `render_vulkan.c`), reads the directory only then, and adds the names it did not know to the load tasks (`tex pack: +N new files`, same workers,
same `EMOTIONALSENSE_TEX_PACK_MAX` budget). Why a second list: the first scan's `g_pj[]` is sorted and `pack_want` searches it without the
lock, so it is never changed after the scan; the new names go to `g_pa[]` (512), appended by the render thread only and published with a release
store of its count, read by the workers under `g_pack_m` and by `pack_want` with an acquire load of the count. A texture the GPU already holds
with the original art is replaced the next time it is looked up (the cache entry made from the original art is not a hit for a pack texture),
that is the next frame that uses it, and inside a song `pack_lookup` still holds a file that became ready in the same scene until the next one.
**Only outside a match (round 64).** The upscaler shares the GPU with the game, and the user saw the game suffer on a Steam Deck, so a match
(scene 3, `psp_scene_now()`) never runs beside it. The game publishes the scene in `<queue>/.scene` (`play`/`out`, written by `es_tex_tick` in
`game/exit_dialog.c` only when it changes, temp file and rename; `MoveFileExA` on Windows); the launcher deletes both state files before it spawns the
game (`es_main.spawn_game`) and `AutoUpscaler` reads `.scene` once a second (`game_in_match`): in a match it starts no batch; a batch in hand is cut short
by a watcher thread that kills the upscaler process (`make_tex_pack.NCNN_SPAWNED` hands each started process to the launcher; `build_pack(on_spawn=)`):
`build_pack` raises `Cancelled`, the staging and batch folders are removed, the files stay in `texqueue/` and nothing reaches the pack (the move into the
pack comes after the last cancel check). When the match is over it starts at once, not after the 30 s (those are kept for the start of the game and for an idle queue). With no `.scene`
(an older game) it behaves as in round 56. The launcher says what it does in `<queue>/.status` (`run <n left> <seq>` while a batch runs, `done <n made> <seq>` when the
queue is empty, `idle 0 <seq>` when interrupted); the game reads it at most once a second and never in a match, and draws a small box in the bottom right corner
("Upgrading new textures (N)" when a batch starts, "New textures ready (N)" when it ends; each fades in, stays 3 seconds and fades out), only over the title, the menus and the song list, never over a dialog, taking no input;
the texts are in `scripts/gen_opt_text.py` (`toast_run`, `toast_done`, five languages). The box has a generation of its own (below), so it costs nothing while it stands still.

**The host overlay is redrawn only when it changes (round 64).** The options dialog (and the exit dialog, the title's version and hint) is drawn on the CPU, pixel by
pixel. Before round 64 the present redrew it on every presented frame (the direct present twice, over black and over white), so with the dialog open a 90 Hz screen
showed 20 frames a second (measured, `docs/diagnostics.md`, "Performance log": `ov_us/call` 49000 at 3x) and the menu crawled while the game itself kept 60. Now
`psp_window_set_overlay_gen(fn)` lets the host say when the picture changes: `es_exit_overlay_gen` (`game/exit_dialog.c`) is a hash of every variable the drawing reads
(dialog and tab and row and values and keyboard list and key names and confirmation box and title and button style and the box's state), `es_overlay_gen` (`game/host.c`)
returns 0 ("unknown, draw every frame") while the speed label fades or the speed UI patches the frame. With the same nonzero number as at the last queued frame and no frame
to read, the Vulkan direct present keeps the layer on the GPU (`dp_overlay`), and the SDL window path keeps the layer it built once (`overlay_layer_apply` in `window.c`: the overlay over black and
over white gives colour and coverage, premultiplied RGBA, blended over each frame inside the box it touches). Navigation is immediate: a key press changes the hash, the next presented frame draws it.
`EMOTIONALSENSE_OVERLAY_GEN=0` turns it off for comparison. The software renderer's capture path (`display.c`) draws the overlay once per capture and was left alone.

On Android nothing runs during the game; when the player comes back to the launcher with the option on (`texpack_auto` preference, a checkbox in
the Textures card; on by default, as on the PC since 0.4.2 (off from 2026-12-08 to 0.4.1; `TEXPACK_AUTO_DEFAULT` in `LauncherActivity.kt`); whoever ticked it keeps the stored value) and a queue, the same job as "Build pack" processes it in the foreground service.

Maximum (`dat2`) per class:

| Class | Textures | Method |
|---|---|---|
| track (notes, gear, combo, judgments, bars, fever, pause menu: everything written while scene 3 is current) | 32 | 4xTextureDAT2_otf, 100 % |
| interface (panels, buttons, fonts, icons, logos, result effects) | 150 | 4xTextureDAT2_otf 50 % mixed with Lanczos 50 % |
| illustration (covers and discs, eyecatch pictures, character art, backgrounds) | 104 | waifu2x cunet, noise 0 |

All three use the same alpha recipe (the colour of transparent texels is bled in from the nearest
visible ones, the alpha goes through the model as a grey picture, no division). The reference pack of
this project is built on a GPU with TextureDAT2 through ONNX Runtime
(`--model texturedat2-onnx`, CC BY 4.0 model, weights pinned by sha256): 286 textures in about 5 minutes
on an RTX 3060, 145 MiB on disk, 702 MiB decoded, 59.9 fps in gameplay at internal scale 4. TextureDAT2 on
CPU takes about an hour (58 minutes for the whole default pack with ONNX Runtime on 16 threads). The
default profile is deterministic (two runs, byte-identical files). `--fast-ncnn` (Real-ESRGAN through ncnn, not
deterministic: ncnn needs `-j 1:1:1` and one batch per image size, 18 of 23 images of 512x256 differed
between two runs with `-j 1:2:2`) is still in `make_tex_pack.py` but the launcher no longer uses it.

**Android.** The app makes the pack on the phone (card "AI textures", `TexPack.kt`): the game runs the dump routes headless
(`GameActivity` with the dump extras, SDL dummy video, one fresh `:game` process per route) on a scratch data folder whose `disc` and
`module` are links and whose `ms` is a copy of the save (the real save is never written; the save md5 was unchanged), then
`libes_texup.so` (`android/texup/es_texup.cpp`, ncnn 20261020 on the CPU, 4 threads: the Adreno 512 Vulkan was slower) writes the 4x PNGs
into `files/textures`. It runs in the foreground service of the prepare job, cancellable and resumable (a finished route has `.done`, a
finished texture is skipped); the app has to stay open with the screen on, because each route is an activity started from it. Measured on
the Zenfone Max Pro M1: 263 textures, dump 2553 s, upscale 593 s, **whole pack 3147 s (52 min)**, 251 MiB in `files/textures`. With the pack
present the game queues new textures in `files/texqueue` and the card offers "Processar N novas". A pack of PNG files copied from a PC (same file
names) still works; a BC7 pack from the PC launcher is turned into ASTC by the Textures tab button ("Converter pacote", `libes_texup.so --compress`).
New packs made on the phone are ASTC `.estx` from the start (`--astc`), 174 MiB for the 263 textures, and the pack loads in the background (round 41g). Build: `scripts/android_build_texup.sh` after `android_build_deps.sh`; the APK carries the 1.2 MB model, never
anything from the game.

`texpack/make_tex_pack.py <dump> <pack> --profile dat2` keeps the older single-model
mode. The software renderer ignores packs; the pack's decoded size is capped by
`EMOTIONALSENSE_TEX_PACK_MAX` (default 1024 MiB).

## Editions

The host is built for one edition of the game: every guest address and struct offset it uses is in `game/editions/<key>.h`
(`kr100`, `us100` and `us200` are filled), the `--wrap` list of the link is made from that table (`-DES_EDITION=<key>`; the kit manifest
lists the wraps of every filled table and `es_build.build_game(edition=...)` compiles with that edition's header and wraps; the Android

**Incremental build stamp (round 59).** `es_build.build_game` keeps `<obj>.o.sha` = hash(source, command line, headers). The header part is one hash of every `.h`/`.inc` under the kit's `runtime/` (`psprecomp/src`, `psprecomp/include`, `game/`, `game/editions`), the generated C folder and `generated/version.h` (rewritten from the manifest first), for the runtime, the game and the generated sources alike: a header that any source may include changes the memory layout or the edition addresses, so any change rebuilds all. Covered by `launcher/tests/test_build_stamp.py` (a fake compiler counts the recompiled objects).
build script takes `--edition`), and the data of the edition lives in the data folder (`kr100`) or in `<data>/editions/<key>/`.
A table also says which face button the game confirms with (`ES_NATIVE_CONFIRM_CROSS`: circle in KR, cross in the US builds) and the
edition's disc layout for the anti-copy check is in `<edition folder>/disc_lba.txt` (`docs/anti-copy.md`). The launcher recognises the edition from the `PARAM.SFO` and the
decrypted module (`launcher/es_edition.py`). Details, the address tables and the study behind them: `docs/editions.md`.

**Wrapped functions are emitted alone (round 58).** `--wrap=psp_func_<addr>` redirects only references that are *undefined* in the object, so a
call to a wrapped function from the file that defines it went to the original and the host's wrapper never ran. `allegrexrecomp emit <elf>
<outdir> djmax --extern <hexaddr> ...` (repeatable) writes each listed function alone in `djmax_ext_<ADDR>.c`; the numbered units keep their
chunking (a function leaving a unit moves no other). The addresses are the `ES_FN_` lines of the edition's table: the launcher reads them from the
kit manifest (`editions.<key>.wrap`), `es_pipeline` from `game/editions/<key>.h`, Android from `kit_manifest.json`. The list is part of the
launcher's `launcher_stamp` (`wraps`) and of Android's `.recomp_stamp`, so a changed list or recompiler regenerates the C of a prepared edition.
`scripts/check_wraps.py <gen> <table>...` counts, in each generated tree, the calls to a wrapped function inside its defining file (must be 0).

## How correctness is decided

There is no golden output to diff against: the thing being recompiled is a
game. Correctness is decided by four measurements, all of them repeatable on a
machine that has the disc.

**Scripted routes.** `scripts/*.script` drive the game by guest state, not by
frame count: each step is anchored to the first vblank where the scene word at
`0x0805E874` changes, so a longer opening does not break them.
`scripts/check_scripts.sh` runs five of them headless (`--renderer null`,
`SDL_AUDIODRIVER=dummy`) and requires every one to reach gameplay and exit 0:

| route | what it proves |
|---|---|
| `gameplay_fast.script` | boot → title → select → gameplay |
| `screens_fast.script` | the menu screens in between |
| `freestyle_4t.script` | FreeStyle 4T list, 41 songs, enter a song |
| `freestyle_select.script` | the style filter (4T → 3.2T → 4.2T) |
| `mode_42t.script` | PLAY MODE SELECT → 4.2T → gameplay |

**The same frames after a change.** With `EMOTIONALSENSE_CLOCK=virtual` the
guest clock is deterministic, so a route must reach each scene at the same
vblank as before the change. A regression that changes timing shows up as a
different frame number, not as a crash.

**Against PPSSPP.** PPSSPP was booted, navigated by game state, and its
screenshot, GE frame dump and per-frame video and audio call counts were compared
with ours (research scripts, not part of the repository). The track and HUD regions
match the reference within 21/255 per channel.

**The game's own verdict.** The disc check is the game's anti-piracy test: it
reads a real sector through `umd0:` and compares timing. `EMOTIONALSENSE_TRACE_UMD=1`
prints the verdict, and a passing run reports `a2`, `a3` and `a4` above 20, 30
and 50 while the punishment counter at `0x130304` stops advancing. Audio is
checked by rate instead of by ear: the mixer must produce 172.3 blocks per
second and Vaudio 21.53, measured from the HLE trace (see `audio.md`).

`ctest` covers the toolkit itself (rasteriser and emitter), not the game.

What is **not** verified automatically: `check_scripts.sh` needs the extracted
ISO, so it does not run in CI and a green CI run says nothing about the game;
the guest frame drifts by one or two between two identical virtual-clock runs,
so animated screens are compared by eye rather than by image diff; the GPU
paths have only been exercised on one vendor; and real Windows is tested by
hand, not by wine alone.

## Debugging

```bash
EMOTIONALSENSE_TRACE_CLOCK=1 ./build/game/EmotionalSense-P3-game     # guest vs real clock
PSPRECOMP_TRACE_GE=2300-2400 ./build/game/EmotionalSense-P3-game     # GE commands for a vblank range
EMOTIONALSENSE_SHOT=2327,4000,9300 EMOTIONALSENSE_SHOT_DIR=/tmp ./build/game/EmotionalSense-P3-game
EMOTIONALSENSE_SCRIPT=@scripts/gameplay.script ./build/game/EmotionalSense-P3-game
EMOTIONALSENSE_TRACE_HLE_THREAD=all ./build/game/EmotionalSense-P3-game  # every HLE call
EMOTIONALSENSE_TRACE_AUDIO=1 ./build/game/EmotionalSense-P3-game        # ring levels, underruns
```

`scripts/gameplay.script` drives boot → song select → gameplay relative to the
scene, so it survives a change in the opening's length. `--frames N --capture
out.ppm` runs headless (with `SDL_VIDEODRIVER=dummy`) and writes a PPM.
`EMOTIONALSENSE_CLOCK=virtual` decodes the opening and reaches the title and
gameplay; the guest clock advances 16.7 ms per vblank (the host runs faster
than real because virtual mode does not wait for wall time) and two runs can
differ by a few frames.


### Static relocation

PSP relocations are *segment-relative*. DJMAX's `.data` is a second segment
at `0xCB540`, so every reference into it must be relocated **before**
recompiling (the recompiler bakes addresses into C). The pipeline does this
in [`launcher/es_prxreloc.py`](../launcher/es_prxreloc.py) (27,358 relocations,
4,757 non-trivial). Without it the game called an instruction word
(`0x8FBF0000`) as a function pointer.

## Building for Windows from Linux (development)

The same C sources build for Windows with MinGW-w64; the window, input and audio backends are
the same SDL2 code used on Linux.

```bash
./scripts/install-deps-mingw.sh     # SDL2 + FFmpeg + Vulkan import lib into work/tools/mingw-deps
cmake -B build-win -G Ninja \
  -DCMAKE_TOOLCHAIN_FILE=cmake/mingw-w64.cmake \
  -DEMOTIONALSENSE_GEN_DIR=$PWD/build/gen
ninja -C build-win
```

`build-win/game/EmotionalSense-P3-game.exe` needs `SDL2.dll`, the FFmpeg DLLs and
`libwinpthread-1.dll` next to it. The generated C is shared with the Linux build, so run the
Linux pipeline once first. This is for development: the released Windows packages are built by
`release.yml` with the kit (llvm-mingw), and the launcher's data folder is
`EmotionalSense-P3-data` next to the program. The distro's gcc-mingw accepts things llvm-mingw does not (`usleep`, `strcasestr`), so CI also runs
`scripts/check_win_syntax.py`, a `-fsyntax-only` pass of every kit source with the release's pinned llvm-mingw (`docs/high-fps.md`, round 0.3.1). The save directory is the bare game id, `ULKS46236`, on every platform (the game passes the saveName `"<>"`, which the firmware and PPSSPP treat as empty), so a save copies between a PSP, PPSSPP and this build. Older builds wrote `ULKS46236<>` (`ULKS46236%3C%3E` on Windows): the host (`hle_SavedataInitStart`), the launcher (`es_prepare.save_dir_of`) and the Android installer (`UpdateInstaller.saveDir`) rename it once, only when the new folder does not exist.

Known limits: the Windows game build was validated under Wine and the Windows launcher by CI, not
yet on real Windows hardware; the Vulkan backend needs a driver that exposes `vulkan-1.dll` and
falls back to software rendering when `vkCreateInstance` fails.

## The six targets

`scripts/make_kit.py --target linux-x86_64|linux-aarch64|windows-x86_64|windows-arm64` assembles the
kit of one target (zig for Linux, llvm-mingw for Windows); `scripts/build_launcher.py --target ...`
wraps it with PyInstaller (AppImage and `tar.gz` on Linux, `zip` on Windows). Each target is built
natively by `release.yml` (the arm64 runners are free for public repositories only). The runtime has
no architecture-specific code (no intrinsics, no inline assembly); the recompiler's output is
byte-identical when it runs on x86-64 and on aarch64 (checked by running an aarch64 build of
`allegrexrecomp` under `qemu-aarch64` on the real EBOOT: 91 files, `diff -r` empty).

## Releasing

`scripts/release.sh 0.3.0` checks the tree is clean, sets `project(VERSION)` in `CMakeLists.txt`,
moves the `Unreleased` section of `CHANGELOG.md` into a dated release section, and runs the tests.
It does not tag or push; it prints the commands. Pushing a `v*` tag runs `release.yml`, which checks
the tag against `CMakeLists.txt` and `CHANGELOG.md`, builds the source tarball and the six packages
(each with its kit), runs `scripts/release_guard.py` over every artefact, and opens a **draft**
release with the notes and `SHA256SUMS`. Publishing the draft is the maintainer's action.
