# Diagnostics: environment variables and tools

Everything here is switched on by an environment variable, without recompiling.
The binary is `./build/game/EmotionalSense-P3-game` in a development tree (the
launcher puts it in `<data>/game/`); the command-line arguments are
`--data --scale --frames --capture --renderer vulkan|software|null --fps`.

## Terminal output (off by default)

The game and the launcher print **nothing** to the terminal by default; only a fatal error
(game data missing, no window, the real-save refusal, a crash notice) gets through, in one or two
lines. The diagnostic log (`confirm: cross`, `render: ...`, `poll[...]`, `exit: ...`, HLE and
trace output) is switched on with any of:

| Switch | Where |
|---|---|
| `--verbose` (`-v`) | game; and the launcher, which passes it on to the game it starts (and prints its own progress) |
| `EMOTIONALSENSE_LOG=1` (or `PSPRECOMP_LOG=1`) | game |
| any `EMOTIONALSENSE_TRACE_*` or `PSPRECOMP_TRACE_*` variable | game: implies the log |

`EMOTIONALSENSE_POLL`, `EMOTIONALSENSE_POKE` and the test routes print through the same log, so
a script that reads them must set `EMOTIONALSENSE_LOG=1` (`scripts/check_scripts.sh` does). The
crash report's "last log lines" are kept with the log **off** as well. Output of other libraries
(Vulkan loader, Mesa, the Gamescope layer) is theirs: it is neither hidden nor changed. Messages go
to stderr (the former stdout lines too); `--version` and `--help` still print on stdout.

## Sync log (for a timing report)

If the notes drift from the music, run the launcher with `--sync-log` (or with
`EMOTIONALSENSE_SYNC_LOG=1` in the environment, the way to turn it on from Steam's launch options)
and play one song. The game's log, with the clock, vblank and audio traces, goes to
`<data folder>/logs/sync-<time>.log` instead of the terminal, and the user name is scrubbed from it
when the game ends. It records the machine (CPU, session type, Gamescope, audio driver), the audio
device the game got, one `clock[...]` line per 60 vblanks (real time, guest time, audio blocks:
the vblank rate and the drift) and one `audio[...]` line per second and channel. The per-frame
picture hash of `EMOTIONALSENSE_TRACE_FPS` is left out on purpose: it would load a small CPU and
change what is being measured.

```
EmotionalSense-P3 --run --sync-log                        # terminal / Desktop Mode
EMOTIONALSENSE_SYNC_LOG=1 %command%                       # Steam launch options (Game Mode)
```

## Renderer report (Vulkan did not start)

On every start the game writes `<data folder>/logs/renderer.log`, whatever the log setting: the
renderer asked for (`requested:`) and the one that runs (`result:`), the environment that matters to
a graphics start (library paths, `LD_PRELOAD`, `VK_*`, `STEAM*`, session and display variables; the
user name in paths is replaced by `~`) and every step of the Vulkan start-up with its `VkResult`
(loader and instance version, layers, extensions, the libraries loaded into the process, instance,
physical devices, device). When Vulkan does not start the game runs the software renderer (1x, slow:
no upscale, and the audio can fall behind) and the launcher says so with a dialog in the language of
the launcher, with the report. `result:` is then `software-fallback (vulkan did not start)`.

A renderer named explicitly (`--renderer vulkan`, the launcher's Renderer = Vulkan option or
`EMOTIONALSENSE_RENDERER=vulkan`) never falls back: the game stops with exit code 3 and the reason.
Leave the option on `auto` for normal play.

This renderer draws offscreen and never presents through Vulkan, so it turns the implicit layers off
for its instance (the Gamescope WSI layer of Game Mode, Steam's overlay and pipeline-cache layers: a
failure inside the Gamescope layer aborts the process). `EMOTIONALSENSE_VK_LAYERS=1` leaves them on.
The launcher also hands the game the system's library environment without Steam's runtime folders in
`LD_LIBRARY_PATH` and without Steam's overlay in `LD_PRELOAD` (`EMOTIONALSENSE_KEEP_STEAM_ENV=1`
keeps them).

```
# Steam Deck, Game Mode: launch options of the shortcut
EMOTIONALSENSE_SYNC_LOG=1 %command%
# Desktop Mode (Konsole), in the folder of the AppImage
EMOTIONALSENSE_SYNC_LOG=1 ./EmotionalSense-P3-0.4.1-linux-x86_64.AppImage --run
```

## Variables

| Variable | Effect | Notes |
|---|---|---|
| `EMOTIONALSENSE_SCRIPT` | button script: `vb:mask:frames`, `@scene+N:mask:frames`, `@scene#k+N:mask:frames`, or `@file` | at most 256 entries, 16 KB buffer |
| `EMOTIONALSENSE_POLL` | up to 8 addresses; prints when the value changes | suffix `:f` prints a float; does **not** disturb the timing |
| `EMOTIONALSENSE_CLOCK` | `virtual` = deterministic clock driven by `g_vtime_us` | without it, a monotonic clock since boot |
| `EMOTIONALSENSE_UNLOCK` | `0` turns the built-in song unlock off | on by default |
| `EMOTIONALSENSE_DUMP_RAM` | writes `psp_mem.ram` (32 MB) on exit | `PSP_RAM_SIZE`; an old note said 16 MB |
| `EMOTIONALSENSE_DUMP_RANGE` | `0xSTART:0xEND:file`; byte-by-byte dump through `psp_read8` | includes the module image, outside the RAM window |
| `EMOTIONALSENSE_SHOT` | list of vblanks to capture as PPM (`2327,4000,9300`) | writes `frame_<vb>.ppm` |
| `EMOTIONALSENSE_SHOT_DIR` | folder of the captures | must exist; default `/tmp` (`%TEMP%` on Windows) |
| `EMOTIONALSENSE_SHOT_EVERY` | capture every N vblanks | can be combined with `SHOT` |
| `EMOTIONALSENSE_WATCH_W` | write watchpoint on one word | **disturbs** the timing; only changes show up; `EMOTIONALSENSE_WATCH_LIMIT` limits the printed writes (default 8) |
| `EMOTIONALSENSE_TRACE_AV` | audio/video calls and a hexdump of the buffers | see `mpeg-psmf.md` |
| `EMOTIONALSENSE_TRACE_MPEG` | ring buffer, demuxed packets, AUs, PTS | see `mpeg-psmf.md` |
| `EMOTIONALSENSE_TRACE_CLOCK` | every 60 vblanks: real time, guest clock, audio blocks, interrupts, vblanks | one line per window |
| `EMOTIONALSENSE_TRACE_CTRL` | buttons read per frame | |
| `EMOTIONALSENSE_TRACE_INPUT` | bits the script injected, and every change of the pressed triggers with the answer of the 2T trigger hook | |
| `EMOTIONALSENSE_TRACE_MSG` | every message window the game opens (vblank, id, call site, shown or skipped) | the result screen's notices, `docs/unlock-table.md` |
| `EMOTIONALSENSE_SHOW_NOTICES` | `1` keeps every result-screen notice even with the unlock on | test aid: the same run with and without the skip |
| (script masks above 16 bits) | `0x10000` left trigger, `0x20000` right trigger, `0x40000` the stick left key, `0x80000` the stick right key, `0x100000` the stick spinning (one direction per read) | test routes for the 2T triggers; `EMOTIONALSENSE_TRACE_CTRL` prints the stick X (`ax=`) |
| `EMOTIONALSENSE_TRACE_UMD` | registration of the UMD callback and the verdict of the anti-copy check | see `anti-copy.md` |
| `EMOTIONALSENSE_TRACE_UTIL` | `sceUtilityGetSystemParamInt` and `SavedataInitStart` | |
| `EMOTIONALSENSE_TRACE_CB` | callback notification/delivery | |
| `EMOTIONALSENSE_TRACE_VPL` | VPL allocations | |
| `EMOTIONALSENSE_TRACE_PACK` | pack removals (`0x7F438`) | |
| `EMOTIONALSENSE_TRACE_HLE_THREAD=<uid>` | one line per HLE call of that thread: `hle[uid@vblank]: name(a0..a3) ra=0x... t=us` | `all` traces every thread |
| `EMOTIONALSENSE_POKE` | `0xADDR:value[:size]` written at every vblank | debugging only; e.g. life at `0x088D12CC:0x42C80000`; pointer paths are accepted (see the README); a leading `<` pokes only before the gameplay scene (a low-level profile for a result route) |
| `EMOTIONALSENSE_SPEED` / `--speed` | `respect` (default) or `original` | see `speed.md` |
| `EMOTIONALSENSE_BUTTONS` / `--buttons` | `auto` (default), `playstation`, `xbox`, `steamdeck`, `switch`, `keyboard` | see `buttons.md` |
| `EMOTIONALSENSE_TRIGGERS_2T` / `--triggers-2t` | `stick` (default) or `lr` | see `buttons.md` |
| `EMOTIONALSENSE_KEYMAP` / `--keymap` | `cross=z,circle=x,...` (what differs from the default) | keyboard keys per PSP action; see `buttons.md` |
| `EMOTIONALSENSE_TEST_CAPTURE_KEY` | a key name (`k`) | test only: presses that key once when the host starts waiting for one (the options dialog's keyboard list) |
| `EMOTIONALSENSE_APP_UPDATE_CHECK` / `--app-update-check`, `--check-update`, `EMOTIONALSENSE_APP_UPDATE_URL` | `on` (default) or `off`; prints current / available; a test URL for the release JSON | see `app-update.md` |
| `EMOTIONALSENSE_TRACE_PAD` | logs every controller the window opens: name, SDL type, vendor:product and the button style it maps to | what Steam Input reports on a Deck |
| `PSPRECOMP_GE_CENSUS=1` | the GE report at exit lists every command the interpreter does not decode (and BEZIER, SPLINE, BJUMP, SIGNAL, TEXLEVEL, which it decodes only to ignore) per game scene: total / with a non-zero argument, and the first distinct arguments | a command that only ever carries 0 is the hardware default being re-sent, not a use of the feature; needs `EMOTIONALSENSE_LOG=1` |
| `EMOTIONALSENSE_TRACE_VBDT=<from>-<to>` | per vblank in the range: the guest clock step (a long frame is several periods), the firmware calls made in between (all, the two MPEG access-unit getters, CheckCallback) and the busiest call names when there were 200 or more | the opening's stream change (round 37) |
| `scripts/measure_opening_ppsspp.py ISO [--seconds N --runs N --out DIR]` | runs PPSSPP (`PPSSPPSDL`, debug log) with a throw-away HOME/XDG, offscreen video and dummy audio (never the user's config or memstick) and prints the frames longer than 30 ms as `index:ms` | the PPSSPP side of `EMOTIONALSENSE_TRACE_VBDT` (round 44); indexes are offset from ours by the extra boot frames; delete the logs after use |
| `EMOTIONALSENSE_TRACE_SPEED` | logs the chart header and the judge's tempo at the song-start call sites | |
| `EMOTIONALSENSE_SHOT_OVERLAY` | `1`: the captures (`EMOTIONALSENSE_SHOT`, `--capture`, F12) carry the host overlay (the speed label, the exit dialog) | a test aid; the window's compositor cannot be captured from a script |
| `EMOTIONALSENSE_OVERLAY_GEN=0` | the host does not tell the window when its overlay changes: the overlay is drawn on every presented frame, as before round 64 | comparison only (`ov_reuse/s` stays 0 in the performance log) |
| `EMOTIONALSENSE_OVERLAY_SHOT=<file>` (+ `EMOTIONALSENSE_OVERLAY_SHOT_EVERY=N`) | the first overlaid frame is written to `<file>` (a `.ppm`); with `..._EVERY` one every N vblanks as `<file>.<vblank>.ppm` | a test aid (dialogs, labels) |
| `EMOTIONALSENSE_WATCH_ALL` | with `EMOTIONALSENSE_WATCH_W=<addr>`: log every write to the address, not only those that change the value seen before the write | finds the writer of a byte the game also rewrites with the same value |
| `EMOTIONALSENSE_PRESENT_FILTER=sharp\|nearest\|linear` (`--present-filter`) | final picture filter from the frame to the window; default `sharp` (whole-number nearest zoom, then linear) | `logs/renderer.log` has a `present:` line with the choice and the scales |
| `EMOTIONALSENSE_AA=off\|ssaa2\|ssaa4` (`--aa`) | supersampling: draws at output scale x 2 or 4, shown reduced with a box filter straight to the window rectangle (no enlargement afterwards; if the window is no smaller than the drawn size nothing is reduced) | the renderer ignores a factor that does not fit under the scale cap (8 on PC, 4 on Android) |
| `EMOTIONALSENSE_TEX_QUEUE=<dir>` | the texture dump rule (a texture seen in three batches, outside VRAM video) but only for keys with no file in the pack and none already in `<dir>`; the launcher sets it to `<data>/texqueue` when the AI pack is on, and "process new textures" upscales the files into the pack (docs/technical.md) | files `<key>.png` in `<dir>`; the end of the log: `tex dump: N files` |
| `<EMOTIONALSENSE_TEX_QUEUE>/.scene` and `.status` (round 64) | the two state files between the game and the launcher's background upscaler. The game writes `.scene` (`play` in a match, scene 3; `out` anywhere else) only when that changes, by a temp file and a rename; the launcher deletes both before it starts the game and upscales only while `.scene` says `out` (no file: as before). The launcher writes `.status` (`run <left> <seq>`, `done <made> <seq>`, `idle 0 <seq>`, atomically); the game reads it at most once a second, never in a match, for the corner box ("Upgrading new textures (N)" when a batch starts, "New textures ready (N)" when it ends; each fades in, stays 3 seconds and fades out) | the game log: `texqueue: scene play at vblank N`, `texqueue: scene out at vblank N`; the launcher's stderr: `HH:MM:SS auto upscale: match started`, `batch start`, `batch interrupted by a match, files stay queued`, `batch end`, `match over` |
| `EMOTIONALSENSE_TEXPACK_AUTO=on\|off` / `--texpack-auto` (launcher), `texpack_auto` in `launcher.json` | with the AI pack on: upscale the textures the game queued, in the background, while it runs (docs/technical.md, "Growing cache"); on by default; takes effect at the next game start; the game itself only reads `<pack>/.added` | `tex pack: +N new files` in the game log |
| `EMOTIONALSENSE_TEX_UPSCALE=off\|lanczos` (`--tex-upscale`) | upscales 4x, on a helper thread, the textures that come back and have no file in the pack (docs/tex-upscale.md); off by default; Vulkan only | `renderer.log`: `tex upscale: ...`; the end of the log: `tex upscale: lanczos, N textures, X MiB, Y ms each`; `EMOTIONALSENSE_TEX_PACK_MAX` bounds the memory |
| `EMOTIONALSENSE_HIGH_FPS=auto\|off\|on` (`--high-fps`) | default `auto`: on for a screen above 62 Hz, VRR included, and a fixed 60 Hz one (paced as 75 Hz) (`renderer.log`: `high fps: on` or `off (auto: ...)`); frames between the guest's 59.94 Hz ones, drawn at the screen's rate with the lane's notes moved on (docs/high-fps.md); needs the Vulkan direct present (on PC it asks for it), off with the software renderer | `renderer.log`: `vulkan: high fps on (...)` or why it stays off; the performance log shows `hfps extra/s=`, `cpu_ms=`, `gpu_ms/extra=` |
| `EMOTIONALSENSE_HIGH_FPS_EFFECTS=on\|off` (`--high-fps-effects`) | with high fps on, the HUD effects whose position, size or transparency change (judgment, combo) are drawn between two guest frames, about one frame late (docs/high-fps.md); on by default | the performance log shows `fx_units/s=` (effect units interpolated) and `fx_frames/s=` (published frames that had any); `EMOTIONALSENSE_HFPS_LOG` marks them (`eff` column) |
| `EMOTIONALSENSE_EXACT_NOTES=on\|off` (`--exact-notes`) | high fps: the notes from their exact place, not guessed (`docs/high-fps.md`); default `on` |
| `EMOTIONALSENSE_LANE_LOG=<file>` | what is behind each quad of the lane, for `scripts/measure_lane.py` |
| `EMOTIONALSENSE_VRR=auto\|on\|off` (`--vrr`) | variable refresh rate (FreeSync, G-Sync): `auto` (default) detects it where the system says so (Linux: GNOME, KDE, sway, Hyprland, COSMIC and gamescope, each by its own tool or properties; see "Detection" in docs/high-fps.md), `on` says the screen is VRR, `off` treats it as fixed. Changes only the log and the choice of path today: the presenter shows a guest frame when it is ready and repeats nothing without high fps, and with high fps the extras stay at the screen's maximum rate | `renderer.log` has a `vrr:` line with the answer and, when it cannot tell, why, and a `vrr source:` line with the source and the raw value (other compositors, X11, Windows and Android: not detected, `auto` keeps the fixed-refresh behaviour); see "Round 42d" in `docs/high-fps.md` |
| `EMOTIONALSENSE_PHASE_LOG=<file>` | Vulkan direct present with high fps: one line per present, `P <id> <acquire us> <journal vblank> <phase> <journal publish us> <why> <guest vblank shown>` (phase -1: the raw frame; `why`: refit, repeat, not-ready, overlay, xj-off, no-journal, hold, or `-`), and `S <id> <us>` when `present_wait` says the screen showed it | `scripts/measure_phase.py <file>`: how often the lane goes back between presents and how far its step is from the screen's own (round 42e) |
| `EMOTIONALSENSE_HFPS_PHASE=acquire` | high fps: the phase of the lane from the acquire plus one refresh (before round 42e), without the display clock and without the slew limit | comparison only |
| `EMOTIONALSENSE_HFPS_HOLD=0` | high fps: the 42e behaviour of the lane (no second matching pass, no skipped-frame movers, no hold of the last extrapolated image instead of a raw frame, no cap on the catch-up) | comparison only (round 42e2) |
| `EMOTIONALSENSE_HFPS_GROW=0` | high fps: without the long-note body rule of round 42e3 (a quad clamped at the lane's edge moves only its free edge; a new unit entering at the top moves with the lane), the 42e2 planner, for comparison | `scripts/measure_hfps_units.py`, `scripts/measure_longnote.py` (`docs/high-fps.md`, round 42e3) |
| `EMOTIONALSENSE_HFPS_V031=0` | high fps: without the round 0.3.1 rules of the planner (matcher sweeps gated by the expected step so a new cap does not take another unit's match; a long note's body at the lane's bottom clamp moves only its top edge, and stops there), the 0.3.0 planner, for comparison | `scripts/measure_hfps_units.py` (`docs/high-fps.md`, round 0.3.1) |
| `EMOTIONALSENSE_HFPS_V031B=0` | high fps: without the remembered lane signatures (round 0.3.1-b: a new unit at the top with the texture, columns and height of a short lane unit seen in the last ~10 s, such as the bar line, moves with the lane from its first frame), for comparison | `scripts/measure_hfps_units.py --tex <bar line texture> --x0 176` (`docs/high-fps.md`, round 0.3.1-b) |
| `EMOTIONALSENSE_PRESENT_WAIT=1\|0` | Vulkan direct present: on by itself with high fps (not on Android), `0` turns it off; `1` turns it on without high fps. Enables `VK_KHR_present_id` and `VK_KHR_present_wait` (when the driver has them) and times when the screen showed each present | with `EMOTIONALSENSE_PERF=1`, `perf-shown[n]: <ms>:<count> ...` after each second: the intervals between two presentations as the compositor reported them, 0.5 ms buckets (`perf-gaps` only sees the present call return, which on a 60 fps game over a 75 Hz screen follows the game, not the screen) |
| `EMOTIONALSENSE_HFPS_MENUS=1` | with high fps on, also extrapolate what moves steadily outside the lane (menus); off by default, see docs/high-fps.md | |
| `EMOTIONALSENSE_PERF=1` also writes `perf-gaps[n]: <ms>:<count> ...` after each second's line | the intervals between two returns of the present call, 1 ms buckets (the last one is 47 and more): on a 75 Hz FIFO screen all of it should sit in 13 | `perf.log` |
| `EMOTIONALSENSE_INTERNAL_SCALE=native` (`--internal-scale native`) | the frame is drawn at the size of the picture on screen (direct present, PC) | `renderer.log`: `vulkan: native resolution, the frame is WxH (F x)` |
| `EMOTIONALSENSE_HIGH_FPS_RATE=<hz>` | the rate the extra frames are paced at (default: the display mode's, else 60); a test aid, with `EMOTIONALSENSE_VSYNC=0` (MAILBOX) it forces a rate the screen does not have | |
| `EMOTIONALSENSE_HFPS_LOG=<file>` (+ `EMOTIONALSENSE_HFPS_LOG_ALL=1`) | one `F` line per published frame with movers or effects (vblank, movers, lane step, judgment line, effect units) and a `U` line per moving or effect unit (vblank, texture address, box, step, lane flag, has step, measured step, `eff`); `_ALL` adds the still units | what `docs/high-fps.md` measured the error with |
| `EMOTIONALSENSE_HFPS_SHOT_EXTRA=1\|both` | with `EMOTIONALSENSE_VK_PRESENT_SHOT=<prefix>:<vblank>`: `1` captures the first extra frame at or after the vblank instead of the real one; `both` captures the next three presents of one run, each with the guest's own newest frame beside it (`<prefix>_<k>_shown.ppm`, `_raw.ppm`) and one log line per capture with the guest and journal vblanks and the phase; `scripts/measure_hfps_shots.py` reads them | the proof by capture in `docs/high-fps.md` |
| `EMOTIONALSENSE_TEX_HASH_CACHE=0` | Vulkan: hash every texture on every draw (no cache) | a test aid; see "Texture hash cache" in `technical.md` |
| `EMOTIONALSENSE_TEX_HASH_CHECK=1` | Vulkan: hash again on each cache hit and log `tex-hash-check: hits=.. stale=..` | a test aid; `stale` must stay 0 |
| `EMOTIONALSENSE_STAGING_CACHED=0` | Vulkan: do not prefer cached (possibly non-coherent) memory for the framebuffer and depth staging | a test aid; `renderer.log` lists the memory types and the one chosen per buffer |
| `EMOTIONALSENSE_STAGING_SYNC=1` | Vulkan: flush and invalidate the staging ranges even on coherent memory | a test aid: runs the non-coherent path on a PC |
| `EMOTIONALSENSE_UPLOAD_SKIP=0` | Vulkan: always copy the guest framebuffer and depth buffer to the renderer (no skip) | a test aid; see "Framebuffer staging" in `technical.md` |
| `EMOTIONALSENSE_UPLOAD_CHECK=1` | Vulkan: compare each skipped upload with guest memory and log `upload-check: ... differs` | a test aid; nothing must be logged |
| `ES_DUMP_JOBS=<n>` | launcher: how many dump routes of the AI texture pack run at once (default `cpu_count / 4`, 1 to 4) | `<data>/textures-dump` |
| `ES_DUMP_SCENELOG=1` | launcher: each dump route also writes the game's scene log to `<dump>/<route>.scene.log` (to prove a route reaches its scenes) | `<data>/textures-dump*` |
| `EMOTIONALSENSE_KEEP_PNG=<file>` | `--compress-textures`: a file of texture keys (one hex key a line) that stay PNG besides the edition's own glyph keys; the launcher passes the union of every edition's `glyph_keys.txt` | pack converter |
| `EMOTIONALSENSE_TEX_DUMP_GLYPH=<dir>` | Vulkan: the button-rewritten textures (`<key>_m<map id>.png`), to compare texel for texel with the dump of the originals | a test aid (button styles, pills) |
| `EMOTIONALSENSE_DEBUG_FB` | logs `SetFrameBuf` changes | |
| `EMOTIONALSENSE_DEBUG_THREADS` | thread creation/end | |
| `EMOTIONALSENSE_DEBUG_VPL` | VPL allocation failures | |
| `EMOTIONALSENSE_FPS` / `--fps` | changes the frame rate (debug tool) | speeds the game up; the default is 59.94 |
| `EMOTIONALSENSE_UNCAP` | `1` removes the frame limit | same |
| `EMOTIONALSENSE_VSYNC` | `0` turns the window's vsync off | with the direct present: MAILBOX or IMMEDIATE instead of FIFO |
| `EMOTIONALSENSE_VK_PRESENT` | `direct` or `copy`: how the Vulkan renderer shows the frame | default `direct` on Android, `copy` elsewhere; see "Direct present" in `technical.md`. `renderer.log` says which was asked for and which runs |
| `EMOTIONALSENSE_VK_PRESENT_SHOT=<file.ppm>:<vblank>` | direct present: writes the swapchain image of that frame (or `<prefix>:<v>,<v>,...` as `<prefix>_<v>.ppm`) | a test aid: what the window shows |
| `EMOTIONALSENSE_VK_HW_LINEAR=0` | Vulkan: bilinear by hand (4 `texelFetch`) at any scale; the default is the sampler above 1x | a test aid: compare the picture and `gpu_ms/frame` |
| `EMOTIONALSENSE_VK_INFLIGHT` | direct present: `0` waits for the GPU at every batch (the old behaviour), `2`/`3` the frames in flight (default 3) | a test aid; compare `gpu_wait_ms/s` in the performance log |
| `EMOTIONALSENSE_VK_PRESENT_FAIL=1` | direct present: pretend its setup failed | a test of the fallback to the copy path |
| `EMOTIONALSENSE_RENDERER` | initial renderer, like `--renderer` | |
| `EMOTIONALSENSE_DATA` | data folder, like `--data` | |
| `EMOTIONALSENSE_AUDIO_OFFSET`, `EMOTIONALSENSE_VIDEO_OFFSET` | like `--audio-offset` / `--video-offset` (ms) | see `docs/av-offset.md` |
| `EMOTIONALSENSE_KEYSOUNDS` | like `--keysounds` (`buttons`, `music`) | see `docs/av-offset.md` |
| `EMOTIONALSENSE_CALIBRATE=1`, `ES_CALIB_AUTOTAP=<ms>[,<ms>]` | like `--calibrate`; the synthetic player | see `docs/calibration.md` |
| `EMOTIONALSENSE_PACK_ORIGINAL` | uses the original `0x7F438` (no wrapper) | A/B escape hatch; breaks on leaving the pause |
| `EMOTIONALSENSE_AUDIO_OUTPUT` | `stereo` (default) or `mono`, like `--audio-output` | mono is the final mix as (L+R)/2 on both channels, speaker and headphones alike |
| `EMOTIONALSENSE_AUDIO_BUF_MS` | `auto` (default), `low`, `normal`, `high` or ms, like `--audio-buf` | device period and, without the next variable, the prefill floor; auto = 32 ms desktop, 40 ms Android |
| `EMOTIONALSENSE_AUDIO_LATENCY_MS` | floor of the prefill target | unset: the value of `EMOTIONALSENSE_AUDIO_BUF_MS` (auto: 32 ms desktop, 40 ms Android) |
| `EMOTIONALSENSE_PERF=1` (or `--verbose`) | the performance log: one line per second to stderr (logcat, tag `EmotionalSense`, on Android) and to `<data>/logs/perf.log` | see "Performance log" below |
| `EMOTIONALSENSE_MIN_DELAY_US=<us>` | experimental, off: a guest `sceKernelDelayThread` shorter than this really lasts this long (up to 5000) | fewer host wakeups; see "Performance log" |
| `EMOTIONALSENSE_HOST_TICK_US=<us>` | experimental, off: how long the host's main loop (the speed, buttons, fever and score hooks) really waits between ticks (400 to 5000, default 400) | same |
| `EMOTIONALSENSE_BATON=targeted` | experimental, off: the baton wakes one waiting thread per release instead of broadcasting | changes which thread runs next (the virtual-clock speed check fails with it); see `technical.md` |
| `EMOTIONALSENSE_PREEMPT=0` | turns off preemption at loop back-edges (on by default with a real clock; never active with `EMOTIONALSENSE_CLOCK=virtual`) | a guest thread that computes for long (loading a song) no longer keeps the sound threads waiting; see `technical.md` |
| `EMOTIONALSENSE_PREEMPT_US=<us>` | how long a thread may hold the CPU before a waiting thread of better priority asks it to yield (200 to 100000, default 3000) | |
| `EMOTIONALSENSE_TEX_THREADS=<n>` | helper threads that decode the rows of big textures (32768 texels or more) beside the caller, 0 to 7, default 3; 0 = all on the caller. The result is the same texel for texel | |
| `EMOTIONALSENSE_PACK_THREADS=<n>` | threads that load the texture pack in the background (1 to 8, default 3, low priority on Linux and Android); the game starts at once on the original textures and each texture changes to its pack version when its file is ready (round 41g) | `renderer.log`: `tex pack: N files, loading on 3 threads in the background`, then `tex pack: ready after X s ... (M compressed)` |
| `EMOTIONALSENSE_PACK_SYNC=1` | wait for the whole pack before the first frame (the behaviour before round 41g; for measuring and for captures that must not depend on when a file is ready) | `loading on N threads (waiting for all of them)` |
| `EMOTIONALSENSE_PACK_DELAY_MS=<ms>` | each pack file waits this long before it loads (a slow disk, to test that a file that becomes ready during a song waits for the next scene: `lookups held back` in the log) | |
| `EMOTIONALSENSE_TEX_COMPRESSED=0` | refuse the GPU-compressed pack files (`.estx`, BC7 or ASTC 4x4) even if the GPU can sample them: the game keeps the original texture for them | `vulkan: compressed textures: BC7 yes/no, ASTC 4x4 yes/no`; the end of the log: `tex pack: ... (N the GPU cannot sample ...)`, `tex images: X MiB alive at exit, Y MiB at the peak` |
| `--compress-textures <dir>` (game binary) | turns every `<key>.png` of the folder into a BC7 `<key>.estx` (all cores) and removes the PNG; the textures the button rules repaint stay PNG; prints `compressed N, failed M` | used by the launcher after it builds a pack |
| `EMOTIONALSENSE_AES_NATIVE=0` | decrypt the game's data with the recompiled Rijndael (`0x81294`) instead of the native one in `game/guest_patches.c` | |
| `EMOTIONALSENSE_AES_CHECK=1` | run both decryptions on every block and log (`EMOTIONALSENSE_LOG=1`) the blocks they disagree on, with a running count | |
| `EMOTIONALSENSE_GE_ASYNC=0` | run every display list inside the guest's GE call, as before: by default a GE thread runs them beside the game (EnQueue and UpdateStallAddr return at once; DrawSync, ListSync and the present wait for it); always synchronous under `EMOTIONALSENSE_CLOCK=virtual` | |
| `EMOTIONALSENSE_HOST_WORK=0` | run display lists, presents and file reads with the guest CPU held, as before: by default that host work runs without it and the other guest threads (sound) run meanwhile; always held under `EMOTIONALSENSE_CLOCK=virtual` | |
| `EMOTIONALSENSE_HOLD_NOTE_MS=<ms>` | with the performance log on, a `hold:` line for every hold of the CPU at least this long (1 to 10000, default 30; at most 500 lines) | |
| `EMOTIONALSENSE_PIN=<cpu,cpu...>` or `big` | keep every guest thread on those cores (`big` = the highest max frequency, plus the next tier when there is a single prime core); the log says what the system accepted | off by default; a test on a phone, not a setting |
| `EMOTIONALSENSE_AUDIO_AHEAD_MS` | guest audio slack (A/B override) | default 0 |
| `EMOTIONALSENSE_CRASH_TEST` | `segv`, `abort`, `guest` or `hang`: provokes that failure about two seconds into the game, to test the crash report | see "Crash reports" below |
| `EMOTIONALSENSE_CRASH=0` | no crash handler, no log tee | |
| `EMOTIONALSENSE_HANG_SECONDS` | seconds without a vblank before a "hang" report (default 20) | |

## Performance log

`EMOTIONALSENSE_PERF=1` (the Android launcher's "Performance log", or `--verbose`) writes one line per second:

```
perf[110]: vblank/s=60.0 switches/s=8895 parks/s=8895 park_to/s=8895 baton_wake/s=0 baton_useless/s=0 handover_wait/s=444 frame_ms avg=16.69 max=17.65 | audio blocks/s=172 underruns=1 (+0) cb/s=43 cb_gap_max_ms=23.1 queue_ms min=81.3 max=81.3
```

- `vblank/s`: guest frames per second (59.94 is a game at speed); `frame_ms`: real time between two vblanks, mean and worst of the second.
- `switches/s`, `parks/s`: CPU handovers between guest threads (every park is one); `park_to/s`: parks that ended by their own timeout
  instead of by a wakeup; `baton_wake/s` and `baton_useless/s`: host threads woken from the baton condition, and the ones that found
  the baton taken again. `handover_wait/s`: parks that let another thread go first.
- `preempt/s`: times a guest thread gave the CPU at a loop back-edge to a thread of better priority that had been waiting (see
  `EMOTIONALSENSE_PREEMPT`); `hold_max_ms`: the longest a thread kept the CPU without handing it over, in that second. A loading
  screen with `hold_max_ms` of 100 or more and audio underruns is the case the preemption exists for; with it on the number stays
  near the preemption limit (3 ms) plus the longest firmware call.
- `hold: <ms> ms by <thread> prio <p> vb <n>, let go in <call> after <ms> ms in it, longest call <call> <ms> ms, best waiter <p|none>, preempt skips <n> (intr <n> cb <n> call <n>)`: one
  long hold (`EMOTIONALSENSE_HOLD_NOTE_MS`). `let go in -` is a preemption (or the boot thread); a hold spent mostly inside the
  firmware call it let go in is host code, which no loop back-edge of the game can interrupt; `longest call` is the longest firmware call
  inside the hold that kept the CPU throughout (one that parked is a wait); `best waiter none` means nobody
  was waiting for the CPU, so the hold starved nobody. The skips are loop back-edges that declined a preemption request, since the
  start, by reason: an interrupt handler, a callback being delivered, or a host-to-guest call inside a firmware call.
- `present=direct|copy shown/s present_ms wait_ms ov_rb/s`: the present mode, frames the direct present showed per second, the presenter's
  mean time per frame (CPU work, the lock, acquire and the present call) and the part of it spent waiting (fences, acquire, the present
  call: with FIFO the vsync wait lands here), and frames a second read back from the GPU for the overlay that patches the frame. All
  zero with `copy`.
  `ov_rb/s` counts frames where the overlay's rectangles (or, without them, the whole frame) were read.
- `ov_calls/s ov_reuse/s ov_us/call ov_ms/s` (round 64): the overlay's cost on the present thread. `ov_calls/s`: presentations that asked for the overlay
  layer (the direct present's decision, or the SDL path's call per presented frame, so with `present=copy` it is also the presented-frame rate);
  `ov_reuse/s`: of those, the ones that kept the layer already there because the host's generation number had not changed
  (`psp_window_set_overlay_gen`); `ov_us/call`: mean microseconds per call (drawing the overlay, or only checking the number); `ov_ms/s`: the
  milliseconds a second all of it took. With the options dialog open and nothing moving, `ov_reuse/s` equals `ov_calls/s` and `ov_us/call` is about 1
  (direct present) or the blend of the dialog's box over the frame (SDL path).
- `pub_wait_ms/s`: milliseconds a second the guest thread waited for the previous publish copy, i.e. for the GPU to finish the frame
  before (not part of `gpu_wait_ms/s`, which is the submit slots).
- `gpu_ms/frame upload=a/m batch=... publish=... blit=... overlay=... (avg/max)`: GPU time per guest frame by stage (average over the
  frames of that second / largest single measurement), from timestamp queries; needs `timestampValidBits` (the start of the
  Vulkan log says `timestamps: N valid bits, X ns per tick`); `upload` = texture uploads and barriers of the batches, `batch` = the
  render passes (the sum over the frame's batches), `publish` = the copy into the front image, `blit` = the presenter's overlay
  upload, bar clear and blit, `overlay` = the overlay quad. Zero with `copy`, except the batches.
- audio: blocks the guest delivered per second, underruns (total, and since the previous line), device callbacks per second, the
  longest gap between two callbacks, and the fullest and emptiest ring in milliseconds.

Every 10 seconds `perf-top[n]` names the firmware calls that caused the most handovers (`name=handovers/timeouts`; "(outside a call)"
is the host's own loop) and `perf-threads[n]` the guest threads that parked most. When the run ends `perf-top[total]` repeats it
for the whole run. On Android the lines `platform: ...` (thread priority and timer slack accepted by the system, the Performance
Hint session, the audio device the driver gave) say what was and was not honoured.

Audio on Android: the performance log's first lines say which SDL audio driver opened and the device buffer it gave (`audio: driver=...`).
SDL 2.30 lists OpenSL ES before AAudio, so without a choice the driver is OpenSL ES (the launcher's "Audio driver" sets
`SDL_AUDIODRIVER` to `aaudio` or `openslES`). `EMOTIONALSENSE_AUDIO_LATENCY_MS` (the launcher's "Audio latency") sets the guest-side
ring's prefill target, not the device buffer, which stays at 1024 frames (23 ms at 44.1 kHz); the log prints both.

Measured on a PC with 16 threads (opening video, `--renderer null`): about 8,900 handovers a second, every one a park that timed
out; `baton_wake/s` is 0, so the baton is not contended: the handovers are the game's own polling (the stream feeder calls
`sceKernelDelayThread(100)` about 6,000 times a second, and the host's main loop ticks every 400 us). The experimental variables above
trade that polling rate for fewer wakeups (`1000`/`1000`: about a quarter of the handovers). Whether that matters on a phone is
what the log from the phone is for.

## Button script

| Form | Meaning |
|---|---|
| `700:2000:5` | CIRCLE at vblank 700, for 5 frames |
| `@1+60:0008:5` | START 60 frames after the **first** entry into scene 1, whatever the current scene is |
| `@2#2+80:0020:5` | RIGHT 80 frames after the **2nd** entry into scene 2, and only while the scene is still 2 |
| `@2#0+80:...` | re-arms on every entry into scene 2 |
| `@file` | one entry per line; `#` is a comment only at the start of a line |

Button masks:

| Button | Mask | Button | Mask |
|---|---|---|---|
| SELECT | `0x0001` | TRIANGLE | `0x1000` |
| START | `0x0008` | CIRCLE | `0x2000` |
| UP | `0x0010` | CROSS | `0x4000` |
| RIGHT | `0x0020` | SQUARE | `0x8000` |
| DOWN | `0x0040` | L | `0x0100` |
| LEFT | `0x0080` | R | `0x0200` |

Scene word: **`0x0805E874`** (`app+4`; the app object is `0x0805E870`). With the
1.02 update the object moves; the host finds it through the pointer at `0xC8B30`.

| Value | Scene |
|---|---|
| 1 | title |
| 2 | song select |
| 3 | gameplay |
| 4 | result |

The pause is internal to scene 3: `app+4` stays 3 during the pause.

## Crash reports

If the game crashes, it writes `<data>/crashes/crash-<UTC date-time>.txt` (and, on
Windows, a small `.dmp` next to it). The launcher then offers to open the folder,
copy the report or open a GitHub issue with a short summary filled in; nothing is
sent automatically.

What the report holds: the version and commit, the target, the operating system,
the renderer and the graphics card, the game options, the scene and the vblank,
the guest registers and call stack, the last 200 firmware calls, a native
backtrace with module-relative addresses and the GNU build-id, and the last 200
log lines. It holds no environment variables (only the game's own options), no
save data and no disc content, and the home folder is printed as `~`.

Kinds: `segv`, `bus`, `illegal-instruction`, `fpe`, `abort` (Linux signals);
`access-violation` and `exception` (Windows); `guest` (an indirect call to a
function that was not recompiled); `hang` (no display vblank for 20 s, the game is
left running).

To read a native backtrace, use the binary of the same commit (the build-id in the
report names it) with `addr2line -f -e <binary> <offset>`; the guest function is the
`psp_func_<address>` that contains the first return address of the guest call
stack. `EMOTIONALSENSE_CRASH_TEST=segv|abort|guest|hang` produces each kind.

## Tools

| Tool | What for |
|---|---|
| `scripts/check_scripts.sh` | runs the repository's routes and fails if scene 3 does not appear |
| `scripts/check_delay_slots.py` | fails if a delay slot is separated from its branch/call |
| `scripts/dump/*.script` | texture-dump routes (experimental texture pack, see `docs/technical.md`) |
| `texpack/make_tex_pack.py` | builds a texture pack from a dump (docs/technical.md, "Texture pack"); the launcher runs it (`--build-textures`) |
| F9 (window) | GE and imports census |
| F12 (window) | immediate capture |
| F11 (window) | full screen at the chosen rate; Alt+Enter is borderless full screen |

## Known pitfalls

| Pitfall | Detail |
|---|---|
| `_Exit` and stdio | `_Exit` does not run the stdio teardown; the host flushes everything before `host_exit_now(0)`, otherwise trace buffers (such as the one of `PSPRECOMP_TRACE_GE_FILE`) are lost |
| Windows: DLLs next to the exe | `EmotionalSense-P3-game.exe` needs `SDL2.dll`, the FFmpeg DLLs and `libwinpthread-1.dll` next to the executable (or on `PATH`); the launcher's kit copies them |
| Windows: `_Exit` hangs under wine | `_Exit` still runs `ExitProcess`, which waits for the DLL detach and hangs with SDL2's audio thread; `host_compat.h` uses `TerminateProcess` |
| wine: prefix in `/tmp` | do not create a wine prefix directly in `/tmp`; wine refuses. Use a subfolder (for example `/tmp/es-prefix`) |
| `timeout` | does not reliably kill the process (it ignores SIGTERM); use `kill -9` with the PID and be careful with `pkill -f` |
| `--capture` | only writes if the loop ends through `--frames`, not if the window is closed |
| Software renderer | 52-72 ms per frame in the song select and, being cooperative, it takes the audio down with it; measure time/audio with `--renderer null` or `vulkan` |
| `build/gen/` | is generated; editing a `.c` there persists because `ninja -C build` does not regenerate it. Back up and restore |
| `--wrap` | only intercepts calls between translation units; never calls inside the same generated `.c` nor indirect calls through `psp_register` |
| Watchpoint | `EMOTIONALSENSE_WATCH_W` and hardware watchpoints disturb the timing and hide races; `EMOTIONALSENSE_POLL` does not |
| Polling 8 addresses | hid the race of the pause-exit crash; 1-2 addresses did not |
| Comparing Vulkan x software | with the real clock, two Vulkan runs differ by about 37% from time shifts; compare under `EMOTIONALSENSE_CLOCK=virtual` or by composition |
| gdb | cannot attach (ptrace_scope); launch under gdb. `psp_cpu` and `psp_mem` have an unknown type: use `((unsigned*)&psp_cpu)[n]` and `psp_mem_ptr(addr)` |

## Recipes

```sh
# headless with a capture (add EMOTIONALSENSE_LOG=1 or --verbose to see the log)
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy \
  ./build/game/EmotionalSense-P3-game --data <copy of the data> --renderer software \
  --frames 6500 --capture out.ppm

# a gameplay route
EMOTIONALSENSE_SCRIPT=@scripts/gameplay.script \
  ./build/game/EmotionalSense-P3-game --data <copy of the data> --renderer null --frames 4000

# scene state and the anti-copy check
EMOTIONALSENSE_LOG=1 EMOTIONALSENSE_POLL=0x0805E874,0x0013027C,0x00130304 \
  ./build/game/EmotionalSense-P3-game --data <copy of the data> --frames 3000

# guest clock against the real one
EMOTIONALSENSE_TRACE_CLOCK=1 ./build/game/EmotionalSense-P3-game --frames 600

# GE trace over a vblank range
PSPRECOMP_TRACE_GE=2400-2409 ./build/game/EmotionalSense-P3-game --frames 2500
```

Always run on a **copy** of the data folder: the routes finish songs, and the game
then writes the save.

## Measurements made under wine, not on real Windows

Everything measured on the Windows side in this repository was measured under
`wine` on a Linux machine. It holds for what is guest logic (routes, scenes,
unlock, audio block rate) and is **not** a guarantee for what depends on the
driver:

- **Video**: `winevulkan` uses the Linux Vulkan driver, so the Vulkan path works,
  but it proves nothing about a real Windows driver.
- **Audio**: wine's `SDL_AUDIODRIVER=dummy` consumes almost exactly 44,100 Hz
  (mixer 172.31 blocks/s, Vaudio 21.53), while Linux's `dummy` rounds the
  1024-frame period to 23 ms and consumes about 0.9% faster (173.8 and 21.68).
  Neither is the WASAPI of the user's machine.
- **Sleep**: `host_cond_until` never returned before the deadline under wine (0
  cases in 1000 attempts per duration), with a maximum overshoot of 0.17 / 0.39 /
  1.57 / 2.16 ms for 1 / 5 / 25 / 35 ms. The 35 ms case is 0.16 ms inside the
  plan's 2 ms limit, and switching to `CREATE_WAITABLE_TIMER_HIGH_RESOLUTION`
  is not possible without giving up the condition variable; extra delay only
  makes the anti-copy read look slower, which is the safe side.
- **Window, focus, closing with the X, F11, F12**: not exercised (the test is
  headless with `SDL_VIDEODRIVER=dummy`).

Testing on a real Windows is the user's: three songs in a row, close and reopen,
and listen for crackle, delay from key to sound, or distortion after the second
song.
