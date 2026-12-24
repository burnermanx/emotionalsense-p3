# High frame rate (`--high-fps`)

`--high-fps auto|off|on` (`EMOTIONALSENSE_HIGH_FPS`, launcher "High frame rate"; default **auto**: on for a fixed refresh screen, 60 Hz included since 0.5.1, off on a VRR one, which already follows the guest; `renderer.log` has a `high fps:` line with the decision and why; decided before the window is made, from display 0's mode, `EMOTIONALSENSE_HIGH_FPS_RATE` overrides it, and the effects follow it). The game keeps running at the PSP's
59.94 Hz: its logic, its audio, its input timing, its judgment windows and its score do not change. What changes is the
presentation. On a screen faster than 60 Hz (75, 90, 120, 144, 240) the presenter draws the frame **again at every refresh**
between two guest vblanks, with what moves shifted to where it will be at that moment.

**60 Hz screens (since 0.5.1, `psp_render_high_fps_60`).** There is no room for extra frames, but the screen's 60 Hz and the game's 59.94 Hz
drift: the presenter is paced as for 75 Hz, so every refresh is drawn with the notes where they are at that moment. Measured on kr100,
headless gamescope at 60 Hz with exact notes: 0.000 px of error, 0 of 1078 presents over 2 px. The parts below that say a 60 Hz screen changes
nothing were measured before this. On phones it costs the journal's copies (the Zenfone's 0.26 -> 0.91 ms of GPU below); not measured there since.

**Windows (since 0.5.1).** One frame waiting for the screen held the game's own copy behind it on the single queue, and the game fell to
38 of 60 fps on a 75 Hz screen. The presenter now sends a frame only when the screen has shown the one before
(`EMOTIONALSENSE_PRESENT_AHEAD=<n>|off`, default 0 on Windows, off elsewhere). This needs `present_wait`: without it `auto` stays off, says so in
`renderer.log`, and `on` can still slow the game. Measured on an RTX 3060 in a VM (59.7 game, 74.7 screen); not on AMD, Intel or Windows
outside a VM.

It is **extrapolation, not interpolation**: no frame is held back waiting for the next one, so there is no latency added. The
frame shown at a refresh is the last real frame, moved on by (time since it) x (its speed).

## Exact note position (`--exact-notes`, on by default since 0.5.1)

`--exact-notes on|off` (`EMOTIONALSENSE_EXACT_NOTES`, `exact_notes`, default **on**; changes at once in the options dialog). Without it the presenter **guesses**
which draws are notes by comparing two frames (next section). With it the game says so: `game/lane.c` wraps the function that draws every rectangle of the lane
and marks each quad (`hfps_mark`, `psprecomp/hfps.h`), found by the caller's return address, with the place of its edges, its speed and the time they are for.

- The game already places the notes from its tick **with the fraction** (`judge+40`, a double): `y = line - (tick - elapsed) * speed * 48 / ticks per beat`. What it
  writes is therefore exact for the millisecond its clock last read (`judge+8`, the system time cut to ms), and only that time has to be added. For a long note
  the uncut ends are computed again, since the game cuts them at the top of the screen and below the line.
- The mark is made when the vertices are allocated, before the GE thread can draw them, and counts only if the drawn rectangle is the same.
  While the song's clock stands still (a pause) nothing is marked.
- **Short notes at the top.** The game draws a short note only once its bottom edge is on the screen, and the picture shown is up to 3 vblanks further on: the note
  came up about 11 px down, not at the top. `ES_FN_LANE_NOTE` moves a note due within 4 vblanks down past the game's test, and the wrap of `ES_FN_LANE_RECT` puts its
  rectangle back, above the screen. Measured at 280 px/s and 90 Hz: the first picture has its bottom edge at 1.8 px (11.0 before). Bar lines have the same test, against a 0 their loop keeps in `f26`: the guest call hook puts
  the same 4 vblanks above the screen there (`ES_RA_LANE_BARS`; 1.3 px, 10.3 before).
- The lane keeps the average delay it had against the music (`xj_mark_delay`), so `audio_offset` and `video_offset` stay right.
- Measured on 2026-12-24 (kr100, Linux, headless gamescope at 75, 120 and 144 Hz; 4T with long notes, 4.2T and 6.2T with the side tracks, speed changed in play, one pause):
  every quad found, error 0.000 px median and p99, delay against the guessed lane +0.03 ms. Without the option 2 to 4 % of the presents have something more than 2 px off
  (4 to 5 % of the long note bodies), and up to a quarter of the draws while the speed changes.
- Check: `EMOTIONALSENSE_LANE_LOG`, `EMOTIONALSENSE_HFPS_LOG` with `EMOTIONALSENSE_HFPS_LOG_ALL=1` and `EMOTIONALSENSE_PHASE_LOG` in one folder (`lane.txt`, `hfps.txt`,
  `phase.txt`), then `scripts/measure_lane.py <folder>`.

## What moves, and how it is found

**The lane (notes and bar lines).** The game draws the lane with ordinary draws of a sprite batch, not a marked block, and the
texture addresses change between runs (`08b88cf0` in the study, `08b88bc0` in the implementation), so the lane is not found by
address. It is found by what it does: at each publish the renderer matches the draws of the frame against the frame before
(same texture, state, size and texture coordinates, nearest step first), and a unit that moved by the lane's speed is a lane unit.
The speed comes from the game (`game/hfps.c`, read at the publish so a tempo change or the easing of the speed shows at once):

    vy = judge+0x20 (current BPM) / 60 x 48.0 x lane+0x1944 (current speed) / 59.94      pixels of 480x272 per guest vblank

(`48.0` is the px per beat at speed 1 at real time; round 41 changed it from 51.6, which came from the H0 study at 2x guest speed and ran about 7 % ahead, see "The lane step (K)" below). A lane unit is shifted by `vy x phi`, where `phi` is the time since the frame
over the guest vblank period (0 to 1), and it never crosses the judgment line (`lane+0x12B0`, 199.0): a note is gone once judged.
Not in the pause (`djmax_song_paused`), not outside the gameplay scene.

**Everything else repeats the frame** by default. With `EMOTIONALSENSE_HFPS_MENUS=1` a unit that moved by the same step in
three frames in a row keeps moving by it (menus, the title). That mode is **off by default**, see the measurements.

## How an extra frame is drawn

`psprecomp/src/hfps.c` (the matching, no Vulkan), `render_vulkan.c` (the journal), `vk_present_impl.h` (the replay):

1. Every `vk_draw` call of a frame is copied into a **journal** (vertices, pipeline key, texture, scissor, blend, push constants)
   and cut into units (a sprite quad, a pair of triangles). At the publish (`dp_publish_front`, GE drained, GE lock held)
   the journal is matched against the previous one and becomes the presentable one.
2. The publish also keeps two images: the colour and the depth the frame **started from** (the colour that the front image held, and the depth
   copied at the publish before).
3. At a refresh with no new frame the presenter copies that start into its own target, draws every call of the journal again
   with the lane units' vertices moved, and sends the result through the same blit chain as a real frame (aspect, filter,
   anti-aliasing, overlay). The overlay (AV label, exit dialog) is the one of the real frame. The song list's speed pills patch the picture itself (the
   overlay reads the frame back), so extras are not drawn while that overlay is up (nothing moves in the lane there anyway).
4. Textures the journal samples are **pinned**: a texture slot used by the presentable journal is not overwritten in place or
   evicted until the next frame replaces it (the video texture changes under the next frame otherwise).

The publish and the presenter share one lock (`g_xj_m`): the base images and the journal never change while an extra frame is
being recorded, and an extra frame never reads what the publish is replacing. The guest is never waited for by the presenter.

## Presenter pacing

Round 42b (changed by 42c below: a real frame is no longer shown raw while something moves): on a FIFO swapchain the presenter has no clock of its own. The present call (two images) is held to the screen's
refresh, so the loop presents at once, one frame per refresh: the real frame when the guest has published one, else an extra, and
when nothing moves (no movers, so no extra) the same frame again (one blit, no journal replay), so the cadence stays the screen's.
Before, the loop slept to a schedule on the host clock (75 exact, the screen is 74.94) and the two clocks beat against each
other: refreshes without a frame, 60 to 75 a second, intervals of 13 and 16-17 ms mixed. The extra's phase is now taken after
the acquire, plus one refresh (the image reaches the screen one refresh after the acquire returns). MAILBOX and IMMEDIATE keep
the schedule. The overlay that reads the frame back (song list pills) is the exception: no repeats while it is up.

The schedule below is what MAILBOX and IMMEDIATE still use.

The pace is the screen's. With FIFO the present call is throttled by the compositor; the loop also bounds itself by the period
of the display mode (`SDL_GetCurrentDisplayMode`, 60 if unknown; `EMOTIONALSENSE_HIGH_FPS_RATE=<hz>` overrides), so MAILBOX and
IMMEDIATE (`EMOTIONALSENSE_VSYNC=0`) do not spin. A VRR screen works like FIFO. With the option on the swapchain asks for the
minimum image count (the fewest frames queued ahead of the screen). The real frame is still shown the moment the guest publishes it.
The extras stop (nothing to show but the real frame) when nothing moves: the pause, a still screen, the software renderer.

## Needs

The Vulkan direct present. On PC the option asks for it (a Vulkan window); with `EMOTIONALSENSE_VK_PRESENT=copy`, with the
software renderer, with a renderer that did not start or when the images cannot be created, it stays off and `renderer.log` says
why (`vulkan: high fps needs the direct present ...`, `high fps: off (the software renderer ...)`).

## Measurements (round 42)

Method: the first song of a fresh save (`scripts/gameplay_fast.script`, 114 BPM, speed 2.5), internal scale 2, Vulkan direct present
in a headless gamescope (`gamescope --backend headless -W 1280 -H 720 -r N`), RTX 3060, real clock, the last 14 s of the song's
performance log (`EMOTIONALSENSE_PERF=1`). Extra frames are the ones the presenter drew itself (`hfps extra/s`).

| screen | present mode | guest vblank/s | guest frame ms avg / max | shown/s | extras/s | presenter CPU ms per extra | GPU ms per extra |
|---|---|---|---|---|---|---|---|
| 60 Hz | FIFO | 60.0 | 16.68 / 17.15 | 60.0 | 0 (the journal is not even kept) | | |
| 75 Hz | FIFO | 59.93 | 16.68 / 17.14 | 74.9 | 15.0 | 0.24 | 1.13 |
| 90 Hz | FIFO | 60.0 | 16.68 / 17.18 | 90.0 | 30.1 | 0.26 | 1.09 |
| 120 Hz | FIFO | 60.0 | 16.68 / 17.20 | 120.0 | 60.1 | 0.26 | 1.14 |
| 144 Hz | FIFO | 60.0 | 16.68 / 17.20 | 144.0 | 84.1 | 0.26 | 1.11 |
| 144 Hz | MAILBOX | 59.93 | 16.68 / 17.21 | 143.9 | 84.1 | 0.22 | 1.12 |
| 240 Hz | MAILBOX | 59.93 | 16.68 / 17.15 | 239.8 | 179.8 | 0.23 | 0.55 |

The guest's frame time does not move (the same 16.68 ms with the option off). Costs per guest frame of the journal itself (only
on a screen above 60 Hz): publish GPU time 0.22 ms -> 1.06 ms (the three extra image copies: start colour, start depth, depth
snapshot; 2x internal scale) and the guest-thread time to copy the draws and match the units (not measured apart; the guest frame time did not move). Process CPU for a 45 s
route at 120 Hz: 6.20 s on against 5.83 s off (direct present both), 1868 extras: about 0.2 ms CPU per extra frame including the
journal. A 60 Hz screen: no difference from off.

**Position error of the lane against G2** (the guest at 2x in the gameplay scene, the H0 prototype, which gives the true position
half a vblank later). The planner of the real code ran at 60 Hz and its phase 0.5 shift was compared with the true move of the same
track over one G2 frame, ~1230 lane units (bar lines and notes) of one song (virtual clock; the G2 run has no frame alignment with
the 60 Hz one because the virtual clock gives it 5 % more px/s, so the pairing is by the track through the same y):

| | mean px | rms | p95 | max |
|---|---|---|---|---|
| repeat the frame (what a 120 Hz screen does today) | 1.91 | 1.94 | 2.63 | 5.19 |
| **extrapolated, phase 0.5** | **0.25** | 0.37 | 0.83 | 3.39 |
| same, only units seen during a speed step (R at the +0.1 ease, n=7) | 0.28 | 0.33 | 0.39 | 0.64 |

The game's own jitter of the lane is 0.69 px rms (H0), so the error is below what the game itself wobbles by. Against the next
real frame (phase 1.0, 568 units of a run with R/L presses): mean 0.29 px, p95 0.65, one unit in 568 off by more than 2 px.
Coverage: 99 % of the bar lines and every moving note (after its first frame) get a step; the first frame of a note has none.

**Menus** (`EMOTIONALSENSE_HFPS_MENUS=1`): the G2 reference does not exist there, because the menus' own motion is counted in
vblanks (running the guest at 2x only makes the same animation faster, it does not produce in-between positions). What can be
measured is how well the step of two frames predicts the next real frame: title and intro, 81 units given a step, 8 % of the
movers covered, 34 of 81 steps off by more than 2 px or at rest (mean error 0.93 px, p95 3.0): bad. The song list: 7 steps, 0 px
error, 5 % covered. So menus stay **off**; the option exists for experiments.

**Zenfone Max Pro M1** (Snapdragon 636, Adreno 512, 60 Hz screen, APK arm64, module recompiled on the device with the option's code, scale 2, title and
demo screens; the gameplay needs a song started by hand): with the option on the screen rate is 60, so the journal is not kept and nothing changes: publish
GPU 0.24 ms (0.25 off), guest frame 16.70 ms (16.68 off), 59.9 vblank/s both, no extras. Before the 60 Hz gate existed (module v26, the journal
active while no extra could be shown) the same screens measured publish GPU 0.26 -> 0.91 ms per frame at scale 2: the cost a 90 or 120 Hz phone would pay
for the copies of the colour and depth, besides the extra frames themselves (not measured: no such screen here).

**Other checks.** The score of `score_max` is 1000000 (weights 6500 / 65 notes) with the option on and off; `score_low` varies from
run to run even with the option off (336615 to 403385 in five runs, the route hammers on timing) and each run satisfies the formula.
The guest's clock is not touched, so notes against music cannot drift: a whole song (119 s) counted 7115 vblanks on and 7113 off
(second-counter resolution), the audio queue stayed 46.4 to 92.9 ms in both. Swapchain captures of extra frames
(`EMOTIONALSENSE_HFPS_SHOT_EXTRA=1` with `EMOTIONALSENSE_VK_PRESENT_SHOT`) show the whole frame correct with the lane between two
real frames, and the AV label drawn on them.

**Not measured:** a song with a tempo change (118 -> 236 -> 118, 150 -> 75 -> 150): no route in the repository reaches one, the
speed routes `speed_a`/`speed_b` stalled at the title in this environment, so the tempo-change path (the speed is read at each publish)
is covered only by the speed steps of R/L; perception on a real fast screen and the true latency to the screen (the swapchain asks
for the minimum image count, no time stamps from the compositor were available); VRR hardware; Windows; the copy path (it refuses);
a 240 Hz screen only through MAILBOX in gamescope.

## Round 42b: cadence and sharpness, measured on KDE Wayland, 2560x1080 at 74.94 Hz, NVIDIA, FIFO

Method: `gameplay_fast.script`, real clock, full screen, internal scale 4 (`EMOTIONALSENSE_PERF=1`), the seconds of the song.
Interval = time between two returns of the present call (`perf-gaps`), 1 ms buckets; 13 ms is the screen (13.34).

| | shown/s, every second of the song | intervals |
|---|---|---|
| before (round 42) | 62 to 75, 13 of 42 seconds below 70 | 13 ms: 1598 of 2969 (54 %), 16-17 ms: 687, 14-15: 322, the rest scattered |
| after, 4x | 74 to 76 in all 42 | 13 ms: 3140 of 3151 (99.7 %), 12 and 15 one-offs |
| after, native, high fps on | 71 to 76 in all 42 (two seconds of 71) | 13 ms: 3112 of 3138 (99.2 %), 15 at 16 ms |

The guest stays at 60.0 vblank/s with the same frame time and the audio underrun counter did not move (2, +0 in every second).

Sharpness of the picture on the swapchain (gamescope headless 2560x1080, the lane and buttons crop, mean of 4 captures; the metric of
round 40b: mean gradient, gradient of the top 0.5 %, laplacian energy):

| | mean gradient | top 0.5 % | laplacian energy |
|---|---|---|---|
| **native** (1906x1080) | 4.56 | 153.2 | 338.8 |
| 4x reduced to 1080 | 4.25 | 137.2 | 245.6 |
| 3x enlarged to 1080 | 4.58 | 120.1 | 186.6 |

Fidelity against 4x, same vblank, lane and buttons, off the edges (a 3 px band round any step above 60 in the sum of channels): maximum
difference 13/255, none above 21; the 2777 pixels above 21 are all in the video behind the lane (its frame differs between two runs).

## Round 42c: every present is drawn for the time it reaches the screen, and the HUD effects (H2)

**What the proof by capture found.** A capture of three consecutive presents of one run (`EMOTIONALSENSE_HFPS_SHOT_EXTRA=both`, see
below) showed that with a FIFO swapchain of two images a guest frame is on the screen at least one refresh after it was published
(the loop learns of it only when the present call before returns, up to a refresh later, and the image then waits one more refresh):
phase 0.8 to 1.7 vblanks at 75 Hz, never 0. Round 42b showed the real frame raw and the extra drawn at phase 1 (clamped) right
before the next real frame, which stalled the lane for a refresh and then jumped. Now, whenever the journal has something that
moves, **every present is drawn from the newest journal for the time it will be on the screen**: the phase is taken after the
acquire, plus one refresh on FIFO, and can go up to 2 when the next frame is late (the lane is deterministic, so it is still
the right place). The raw guest frame is shown only where nothing moves, in the pause, on a 60 Hz screen and with an overlay that
reads the frame back. In the performance log `hfps extra/s` is now the presents drawn from the journal (about 75 a second in
the middle of a song), not 15.

**Effects (`--high-fps-effects off|on`, `EMOTIONALSENSE_HIGH_FPS_EFFECTS`, launcher "High frame rate: effects", on by default).**
The lane is extrapolated and has no delay. The HUD effects that are animated in position, size or transparency (the judgment
"MAX 100 %", BREAK, the combo, the rings of a hit) cannot be extrapolated, their motion is not constant; they are drawn
**between the frame before the journal and the journal**, which delays those draws by about one frame (17 ms at 60, with the
refresh on top). How a unit becomes an effect (`hfps_effects`, `psprecomp/src/hfps.c`), at the publish, in the gameplay scene only:

- it is not a lane unit, and its key without the size (texture, state, texture coordinates) occurs the same number of times in
  this frame and the one before, the k-th of one being the k-th of the other (`ekey`);
- the same number of vertices, nothing moved by more than 48 px, and something changed: a vertex by 1.5 px or more (position or
  size) or a colour channel by 12 or more (transparency). A change below that is the game's own 1 px bobbing of some bars at 30 Hz and
  is left alone: it would put most frames on the slow path for nothing;
- what changes its texture coordinates (a flipbook: the Fever flames, explosions), what appears or disappears between the two
  frames, and units whose key count changed stay as the game drew them, in frame N.

At a present with phase `phi` the effect units are drawn at `lerp(frame before, frame, t)` in x, y and each colour channel with
`t = clamp(phi - refresh/16.68 ms, 0, 1)`, so the span of phases a journal is shown for (from one refresh after its publish)
maps to the whole step and the next journal continues where it ended. The previous frame's vertices of the effect units are
copied at the publish (`xj_t.pv`), so no third journal is needed.

**The capture.** `EMOTIONALSENSE_HFPS_SHOT_EXTRA=both` with `EMOTIONALSENSE_VK_PRESENT_SHOT=<prefix>:<vblank>` writes, for the
next three presents, `<prefix>_<k>_shown.ppm` (what went to the screen, cut to the picture) and `<prefix>_<k>_raw.ppm` (the
guest's own newest frame at that moment, from the front image), and logs one line each: guest vblank of the present, of the raw
frame, of the journal, the phase and the effects' `t`. The buffers are made a second earlier, so a capture is a GPU copy and does not
slow the presenter (the first version stalled it and the capture itself changed the rhythm it was measuring).
`scripts/measure_hfps_shots.py <prefix> <log>` finds the lane's offset in each image (row contrast profile of the lane columns,
the rows that are a band in all six images dropped) and compares the shown image with `raw(journal) + step x phase`. It needs Pillow and numpy and
reads only the files you name; the images are the game's picture, they stay in the folder you give.

Proof, `score_max` route, full screen 2560x1080 at 74.94 Hz, KDE Wayland, NVIDIA, FIFO, native scale (picture 1906x1080,
one guest vblank of the lane = 14.24 px on the formula's step):

| capture at vblank | shot | raw vblank | journal | phase | expected px (raw + formula step x phase) | measured px | error px | objects shown / raw |
|---|---|---|---|---|---|---|---|---|
| 1650 | 0 | 1651 | 1651 | 1.121 | 15.96 | 15.99 | +0.02 | 2 / 2 |
| 1650 | 1 | 1652 | 1652 | 0.894 | 25.72 | 25.98 | +0.26 | 1 / 1 |
| 1650 | 2 | 1652 | 1652 | 1.693 | 37.09 | 36.96 | -0.13 | 1 / 1 |
| 1830 | 0 | 1831 | 1831 | 1.258 | 17.92 | 17.95 | +0.03 | 1 / 1 |
| 1830 | 1 | 1832 | 1832 | 1.030 | 28.42 | 28.36 | -0.06 | 1 / 1 |
| 1830 | 2 | 1833 | 1833 | 0.855 | 39.21 | 35.33 | -3.88 | 1 / 1 |

Offsets are from the first raw frame of the capture. No object appears twice (the shown image has as many objects as the raw frame of
its journal, in all six). Five of six are within 0.3 px of the position the formula gives; the sixth is 3.9 px (0.27 vblank) off, which is the
game's own jitter: the raw frames of the same capture are 13.0 and 13.75 px apart for one vblank, the formula says 14.24, and the
game's lane has 0.69 px rms of noise at 480x272 (2.7 px at this size, round 42). **A finding: the lane's real step in these two
captures is 0.91 to 0.95 of the formula's** (13.0 and 13.5 px against 14.24 over one vblank), the same 7 % as the
y steps of the units in the log (3.25, 3.375, 3.25 against 3.587 at 480x272). The planner takes any step within 3.2 px of the model, so
this does not break anything, but the extrapolation runs 7 % ahead in that part of the song; the formula's constant
(`K = 51.6`) or the BPM read at that moment is worth a look in a later round.

**H2 measured** (same route, 44 s of the song, native, effects on against off, `EMOTIONALSENSE_PERF=1`):

| | effects on | effects off |
|---|---|---|
| effect units interpolated | 77 a second, 4.2 per frame that has any, in 18.4 frames a second (30 % of the published frames) | 0 |
| presents drawn from the journal a second | 47 (avg, 0 to 75) | 44 |
| GPU time per such present | 1.78 ms | 1.69 ms |
| guest vblank/s | 60.0 (59 or 60 in every second) | 60.0 |
| shown/s | 74 to 76 (the two seconds of the song loading excepted, 51 and 75) | 74 to 76 (same) |
| audio underruns | 2, +0 in every second | 2, +0 |

Most of the units are the rings of a hit (a texture region drawn 3 to 4 times, growing and fading) and the combo and judgment sprites.
Captures at the start of a combo (`MAX 1 %`, `COMBO 1`; vblank 1151) show the judgment and combo at the right place and size in the
three shown images, the third raw frame being the one where the judgment has started to fade; nothing outside its place.
Not measured: a G2 reference for the effects (their animations are counted in vblanks, running the guest at 2x only makes them
faster), the Zenfone (a 60 Hz screen: the journal is not kept, so there is nothing to interpolate and nothing is delayed), and what an
effect that appears and disappears inside one frame looks like at 144 or 240 Hz.

## Round 42d: variable refresh rate (FreeSync / G-Sync), `--vrr auto|on|off`

`--vrr auto|on|off` (`EMOTIONALSENSE_VRR`, launcher "Variable refresh rate (VRR)"; default `auto`).

**What was found.** Method: LG UltraWide 2560x1080, VRR range 40 to 75 Hz (EDID), RTX 3060 driver 620.73, GNOME 51 Wayland (mutter),
the system's "Refresh rate: Variable" on, full screen, Vulkan direct present (FIFO, 2 images), native scale, no change to the
present mode. The time between two presents is measured **as the compositor reports it**: `EMOTIONALSENSE_PRESENT_WAIT=1` enables
`VK_KHR_present_id` and `VK_KHR_present_wait`, and a thread waits for each present id (`perf-shown` in the performance log, 0.5 ms
buckets). The older `perf-gaps` (the return of the present call) cannot tell a fixed screen from a VRR one: with a 60 fps game over a
75 Hz screen the queue never fills, so the call returns on the game's rhythm in both cases.

**Does mutter apply VRR to the full-screen window with our present mode? Yes**, with no change in the application: with the system
setting on, the screen shows a frame every 16.7 ms, the game's rate; with it off the same binary shows 13.3 and 26.7 ms in turn
(a 60 fps game on the 75 Hz grid: 3 of 4 intervals at 13.3 ms and 1 at 26.7 ms, judder). The temporary switch used for the
comparison was made through mutter's `ApplyMonitorsConfig` (method 1, not saved) and undone.

| `gameplay_fast`, native, 35 s of the song (seconds 6 to 40) | intervals between presentations | guest vblanks / shown |
|---|---|---|
| fixed 75 Hz, high fps off | 13.0 to 13.5 ms: 74.5 %, 26.0 to 27.0 ms: 24.9 % (mean 16.7) | 2012 / 2013 |
| **VRR, high fps off** | 16.0 to 17.5 ms: 93.6 %, 13.0 to 13.5: 1.8 %, 14.5 to 15: 1.5 %, 18 to 18.5: 1.7 %, 31.5: 0.5 % (mean 16.72) | 2015 / 2016 |
| fixed 75 Hz, high fps on | 13.0 to 13.5 ms: 98.9 %, 26.5: 0.8 % | 2012 / 2580 |
| VRR, high fps on | 13.0 to 13.5 ms: 96.4 %, the rest from 14 to 19 ms (3 %) | 2014 / 2576 |

A whole song (`score_max`, 6261 guest vblanks in the seconds 25 to 130, three VRR runs, high fps off): 98.6 %, 94.9 % and 94.4 % of the
intervals in 16.0 to 17.5 ms (mean 16.70, 16.68 and 16.69 ms), against 0 % on the fixed screen (74.6 % at 13.0 to 13.5, 25 % at
26.5). **No repeated frame**: presentations minus guest vblanks over the song were -1, -2 and -4 (0.06 %: the seconds' edges,
and the guest's catch-up after the stall below), so the drift against the music is within a frame in two runs and 4 in the
run with the double stall. With high fps on and VRR (the same song): 99.0 % at 13.0 to 13.5 ms (7841 presentations in 105 s, 74.7 a second; 6261 guest vblanks).
Underruns of the audio in the song: the same in every mode (see the stall below), none added by VRR.

**A stall of the guest, not of the presenter.** In every run of this route, VRR or fixed, the guest has two frames of 216 and 335 ms
in a row somewhere between seconds 70 and 86 of the run (the same two values in the fixed run, `frame_ms max` 216.7 and 336.0),
which costs one audio underrun and a catch-up second (63 vblanks). It is in the guest's own frame time, so it is not the presenter's; the
cause was not looked for (some work the song does at that point, a video or an effect).

**Present mode and what `--vrr` changes.** Nothing needed to change in the present mode: FIFO on a VRR window already follows the
presents (mutter lets the compositor flip at the time of the present, and holds a present no earlier than the mode's maximum rate, which
is also what keeps the high fps extras at 75 a second). Without high fps the presenter only presents when the guest published a frame,
so no frame was ever repeated; with high fps the extras are drawn at the screen's maximum rate as before (the 42c drawing for the time the
picture reaches the screen: the one-refresh lag it assumes is the maximum rate's, which a VRR screen also has). So `--vrr` today decides
the report and the code path, and leaves the pacing as it is; `off` and `on` only say what the report says. A lower uniform rate for
the extras (say 60 Hz on a 40 to 75 Hz range) was **not** built: paced against a FIFO present that is already throttled at the maximum, the real frames
and the extras interleave unevenly (a try at 66 Hz gave 13 and 16.5 ms in turn), and it needs a clock of its own.

**Detection.** `auto` asks the system:
- GNOME (mutter) on Linux: `org.gnome.Mutter.DisplayConfig.GetCurrentState` through `gdbus`: the current mode of a monitor has
  `'refresh-rate-mode': <'variable'>`. Any monitor counts (a multi-monitor setup with VRR on one of them reads as on).
- `/sys/class/drm/*/vrr_capable` says only that a monitor can; it is not there on NVIDIA at all, and says nothing of the setting. Not used.
- Round 42f: more sources, picked by the environment (`XDG_CURRENT_DESKTOP`, `SWAYSOCK`, `HYPRLAND_INSTANCE_SIGNATURE`, gamescope variables), run once, 2 s at most each, no privilege. `renderer.log` has `vrr source: <source>, raw: <what was read>`.

  | Source | What is read | Status |
  |---|---|---|
  | GNOME mutter | as above | **measured** here (GNOME 51, VRR on: answer on) |
  | gamescope (Deck game mode, Bazzite, ChimeraOS) | root properties of its X server, read with the libX11 SDL loads (dlopen): `GAMESCOPE_VRR_ENABLED` and `GAMESCOPE_VRR_CAPABLE` (on needs both), `GAMESCOPE_VRR_FEEDBACK` only logged | **measured** with gamescope 3.17 headless: `-r 90` gives 0/0/0, with `--adaptive-sync` 1/0/0 (headless is never capable, so off); on a real VRR panel CAPABLE=1 is not confirmed |
  | KDE Plasma | `kscreen-doctor -j`: `outputs[].vrrPolicy` 1 or 2 is on (2 = automatic, on while a window asks), 0 off | parser from the documented JSON; tool absent here, **not tested** on KDE |
  | sway | `swaymsg -t get_outputs -r`: `adaptive_sync_status` enabled/disabled | parser from the documented JSON, **not tested** |
  | Hyprland | `hyprctl monitors -j`: `vrr` true/false | parser from the documented JSON, **not tested** |
  | COSMIC | `cosmic-randr list`: line `Adaptive sync: <value>` | wording **not confirmed**, parser tolerant, **not tested** |
  | X11 (any) | `vrr_capable` only says capable | not used, reason in the log |

  The parsers are in `src/vrr_probe.h`, tested in `tests/test_vrr_probe.c` (the samples say which are real). A missing tool, or a field an older version does not have, gives "cannot tell" with the reason in the log.
- Other compositors and X11: nothing readable without privilege. Windows: no call tells that a screen is in
  G-Sync / FreeSync mode (DXGI's `PRESENT_ALLOW_TEARING` says only that it can); nothing is detected. Android: ignored, the system handles it.
- If it cannot tell, `auto` is the 42b/42c behaviour and `renderer.log` has the line `vrr: off (auto: cannot tell, <why>; --vrr on says it is)`.
  Because the pacing is the same either way, a wrong answer costs nothing but the line in the log.

**The lane step (K), measured and not changed.** The 42c capture found the lane at 0.91 to 0.95 of the formula. The log of the
published frames (`EMOTIONALSENSE_HFPS_LOG`, now with a `hfps: bpm .. speed ..` line when the song's values change) gives, for the lane units that
had a measured step (`dy`), the ratio to the formula's `vy`; native, high fps on, 3000 frames each:

| song (BPM, speed that Auto Velocity set) | lane units | median step / formula | mean (steps within 0.7 to 1.3) | K that matches |
|---|---|---|---|---|
| 114, 2.5 (first song) | 2145 | 0.941 | 0.930 | 48.0 |
| 152, 2.5 (a song down the list, speed eased to 1.6447) | 1810 | 0.941 | 0.930 | 48.0 |
| 105, 2.381 (Trip) | 1104 | 0.941 | 0.930 | 48.0 |

The ratio is the same in three songs of different tempo and speed, so the BPM and speed reads are right and the constant is the
issue: `LANE_K = 51.6` (from the H0 study at 2x guest speed, which also ran 5 % fast against real time) matches the step per vblank at
real time as about **48.0**. The step is quantised (3.19, 3.25, 3.375, 3.44 px in 480x272 against 3.587 by the formula; 2.0 and 6.0 pairs
at a frame the game skips). The planner takes any step within 3.2 px of the model, so nothing broke; a K of 48 would take the 7 % out. Not
changed in this round (asked); the next one can set K (and check it against the G2 run at a real clock).

## Round 41: K = 48.0 and `--high-fps auto`

**K.** `LANE_K` is now 48.0 (it was 51.6). Measured again after the change on the first song of the fast route (`gameplay_fast`, native,
high fps on, 3000 guest frames, `EMOTIONALSENSE_HFPS_LOG`): 1486 lane units with a measured step, **median step / formula 1.017, mean
1.001** (steps within 0.7 to 1.3; 1485 of 1486). Round 42d's 0.93 to 0.94 is gone.

**auto.** The default `--high-fps auto` is on only when the screen is fixed refresh and its mode is above 62 Hz. With VRR detected on
(GNOME, see round 42d) it is off: the screen already shows each guest frame when it is ready, and extras would only push it to
its maximum rate. A 60 Hz screen was off too until 0.5.1. The decision is taken in the window thread before the window exists (high fps needs
the Vulkan window, the direct present, which is asked for when the window is made). Checked on GNOME Wayland, LG 2560x1080 at 75 Hz:
VRR on gives `high fps: off (auto: the screen is in variable refresh mode, which already follows the guest's rate, mode 75 Hz)`; with the
mode set to fixed (`ApplyMonitorsConfig`, method 1, temporary) it gives `high fps: on (auto: fixed refresh screen at 75 Hz)`. Android
cannot tell VRR, so it decides by the mode's rate (a 60 Hz phone: on since 0.5.1). `on` and `off` are as before.

## Round 42e: the Steam Deck (game mode, gamescope): the phase comes from the display, and the lane never goes back

**Report.** Steam Deck OLED, game mode (gamescope), high fps on (VRR off), 90 fps shown by the Steam counter: the notes "flash" going down. In
a 30 fps video the lane position stops, goes back 3 to 5 px and jumps 18 to 19 px against normal steps of 6 to 8. A still capture is right.

**What it is.** The position of the lane at a present is `pos(journal) + step x phase`, `phase` in guest vblanks. Two things were wrong:
- *Where the picture shows.* The old phase took "the acquire returned, plus one refresh". Under gamescope the swapchain has **3 images**
  (the layer's minimum) and the acquire returns when the compositor hands one back, not on the refresh: measured here (gamescope 3.17, headless, 90 Hz) the
  image is on the screen **2 refreshes** after the acquire (`present_wait`: shown id N at the same instant as the acquire of N+2), so phases ran 0.67 vblank
  short, and the phase went past the cap of 2.0 at the third present of each guest frame (a stall, then a jump).
- *A late guest frame.* A phase is counted from the publish of the newest journal. When the next frame is published later than predicted, the
  extrapolation has run past where the frame is; the frame comes, the phase restarts near 0 and the lane goes **back**; when late frames
  come in a bunch it jumps.

**Fix.** (1) With `VK_KHR_present_wait` (now on by itself with high fps, except on Android: `EMOTIONALSENSE_PRESENT_WAIT=0` turns it off) the
time the screen shows a present is predicted from the display itself: the last present known to be shown plus one measured screen period per
present since (`g_pw_period`, a running mean of the gaps between shown presents), moved on by whole periods if that is already past. Without
`present_wait` (Android, a driver without it) the old estimate stays. (2) The lane's place `T = journal vblank + phase` is **slew limited**: each
present moves it from the last one by 0.5 to 1.5 times the time that passed, so a miss is absorbed over a few presents; a difference above 3
vblanks (a scene change, a stall) starts over. The phase cap went from 2.0 to 4.0 (the queue is 2 refreshes deep). The effects' `t` follows the new phase.

**Measure** (`scripts/measure_phase.py`, `EMOTIONALSENSE_PHASE_LOG=<file>`: one `P` line per present with the journal vblank and the phase,
one `S` line per `present_wait` with the time the screen showed it). T must never go back, its step must be the time between two shown presents
over the guest period, in px of 480x272 at 3.6 px per vblank. `gameplay_fast`, native 3x, `gamescope --backend headless -r N -W 1280 -H 800`,
the first song, presents after the 1500th:

| | going back | T step minus screen step, stdev | pairs off by more than 1 px |
|---|---|---|---|
| 90 Hz, clean, before (acquire + 1 refresh) | 0 of 1916 | 0.05 px | 0 |
| 90 Hz, clean, after | 0 of 1907 | 0.01 px | 0 |
| 120 Hz, clean, before / after | 0 of 2716 / 0 of 2709 | 0.05 / 0.05 px | 0 / 0 |
| 75 Hz, clean, before / after | 0 of 1443 / 0 of 1454 | 0.05 / 0.06 px | 0 / 0 |
| **90 Hz, game and compositor loaded, before** | **81 of 413 (19.6 %), 62 of 346 (17.9 %) in a second run** | 5.5 px | 75 %, 87 % |
| 90 Hz, loaded, after | 0 of 1471 | 0.06 px | 1 (0.1 %) |
| **120 Hz, loaded, before** | **65 of 391 (16.6 %)** | 7.0 px | 87 % |
| 120 Hz, loaded, after | 0 of 1953 | 0.05 px | 0 |

"Loaded": six busy loops and the game on the same six cores, internal scale 3; the guest then misses its 60 Hz often (frames of 20 to 340 ms)
and the song may be at a different point in the two runs, so the counts of presents differ; the lines to read are the percentages. A
clean headless gamescope paces regularly, so the error of the old estimate is not seen there, only a constant offset (the picture shows
two refreshes after the acquire, not one). The first version of the display clock, with the cap still at 2.0, was worse than the old
estimate (0.54 px stdev, 8 % of the pairs off by more than 1 px): the phase went to the cap at the third present of every frame. Not
measured: the Deck itself (its compositor, a DRM backend, a slow APU, Steam's overlay and frame limiter); here the loaded runs stand for
"the guest and the compositor are late", not for what the Deck does. `EMOTIONALSENSE_HFPS_PHASE=acquire` brings the old estimate back
(for comparing; the slew limit is off with it, the cap of 4.0 stays).

**Log.** `renderer.log` now has `display: <Hz> (<source: SDL display mode, size, video driver, or EMOTIONALSENSE_HIGH_FPS_RATE>); gamescope: yes|no (<how it
was told: GAMESCOPE_WAYLAND_DISPLAY, XDG_CURRENT_DESKTOP, ENABLE_GAMESCOPE_WSI>)` and, a few seconds after the start (the swapchain is made
later; the host writes the file again at frame 300), `vulkan: direct present: present mode <asked> asked, <got> got (supported: ...), N images
asked, extent WxH, present_wait/present_id on|available|not offered`. Under gamescope `--vrr auto` no longer asks the GNOME service (it answers
for another session): `vrr: off (auto: cannot tell, gamescope does not say ...)`.

**Not done.** `VK_GOOGLE_display_timing` (gamescope's layer offers it, with the refresh cycle and the actual present time of each image): `present_wait` gave the
same information with code that already existed. Turning high fps off under gamescope: not needed, not done.

## Round 42e2: raw frames in the middle of the motion (the Deck still shook)

**Report.** After 42e the Deck (game mode, 90 Hz, `present_wait` on, 3 images) still showed the notes shaking. The phase of the extrapolated presents
was perfect, but 157 of 1148 presents of the gameplay (14 %) were **raw** (phase -1), between extrapolated ones: the raw frame is the guest's
frame without extrapolation, 1.5 to 2 frames behind its neighbours; the lane steps back and jumps. `measure_phase.py` of 42e ignored the raw
ones, so it measured "0 going back".

**Reason, measured.** `EMOTIONALSENSE_PHASE_LOG` has, per present, `<why raw, or ->` and the guest vblank shown, and `measure_phase.py` counts the raw presents
inside the run of extrapolated ones (short runs, 8 or fewer, are "in motion") and the lane's place T over all presents (a raw one has T = the guest vblank it shows).
Reproduced locally (gamescope headless 90, `gameplay_fast`, scale 3, no load; the Deck's 14 % is of the same size as the 3.6 % + the idle gaps here):
- every 6th or 7th guest frame the planner (`hfps_plan`) found **no mover**: the lane's one note had a different `key` from the frame before (the key has the drawn
  size and the texture coordinates of the first vertex; the log shows the same texture, the same size within 0.25 px), so it was matched to nothing and
  counted as a new sprite. That journal has `nmov = 0`, `g_xj_ready` is 0, and the presenter draws **raw** for the 2 presents until the next frame ("not-ready", then "repeat"
  from the idle path of `window.c`). A present that started before the publish and found the journal gone also drew raw ("no-journal").
- the overlay of the host (`psp_window_overlay_needs_frame`) as a reason: 0 raw presents in motion in the runs here (44 in the whole menu part, outside the motion).

**Fix.** (1) `hfps_plan`, a second pass for the units the first did not match (few of them, a linear scan): same texture and state (`skey`) and a drawn size within
0.6 px, same hypotheses as before (still, the lane, the last step). The lane note is then a mover in every frame. (2) A lane that moved 2 to 4 vblanks since the journal
before (the guest skipped frames on a loaded machine) is a mover too. (3) When the journal is still not ready while the lane was moving (the new frame has no mover:
the end of a row of notes, a scene), the present **holds the last extrapolated image** (`g_xf_color`, kept as it was) instead of the raw frame, for at most 4 presents in a row and while
the frame is at most 3 guest vblanks past the journal that image came from, in the same scene; a hold never steps back, and the lane's slewed place is not advanced while holding (the next present catches up,
by 1.5 times a present's step at most). No hold with an overlay that reads the frame back (the raw frame stays there: its overlay is of that frame).
`EMOTIONALSENSE_HFPS_HOLD=0` brings back the 42e behaviour (no second pass, no hold, no cap on the catch-up) for comparing.

**Measure** (`scripts/measure_phase.py ... --skip 1500`, presents between the first and last extrapolated one):

| | raw in motion | T going back, counting the raw ones | pairs off by more than 1 px |
|---|---|---|---|
| 90 Hz, no load, 42e (`HFPS_HOLD=0`) | 124 of 3436 (3.6 %) | 98, worst 1.96 vblank = 7.1 px | 0 (0.0 %) |
| 90 Hz, no load, 42e2 | **0** | **0** | 96 (4.4 %) |
| 120 Hz, no load, 42e / 42e2 | 158 (3.2 %) / 5 (0.1 %) of ~5000 | 101 (5.3 px) / **0** | 1 / 109 (3.6 %) |
| 90 Hz, loaded, 42e | 128 of 551 (23 %) | 65, worst 4 vblanks = 14 px | 151 of 203 |
| 90 Hz, loaded, 42e2 | 10 of 481 (2.1 %) | 2 (6.9 px) | 278 of 334 (the guest is slow) |
| 120 Hz, loaded, 42e / 42e2 | 146 of 717 (20 %) / 20 of 798 (2.5 %) | 76 (14 px) / 4 (5.4 px) | 224 of 308 / 457 of 601 |

The pairs off by more than 1 px that remain are the holds at the idle gaps between rows of notes (nothing moves; a hold of 4 presents, then the raw frame).
Not measured: the Deck itself, a real compositor; the "loaded" rows (six busy loops on the game's six cores, with another job running on the machine) have the guest at a fraction of 60 Hz, so the picture is jumpy anyway and a few raw presents in motion remain (frames in bunches, beyond the hold's limits).

## Round 42e3: long notes (the body is cut by the lane's edge)

**Symptom** (Deck, 42e + 42e2 + 42f): the notes glide, but long notes look wrong, mostly the head (the bottom end) and the tail (the top end).

**Cause, measured.** Route `scripts/freestyle_4b_long.script` (FreeStyle, CLASSIC 4T, "Leave me Alone", 31/41, which starts on long notes; `_hold` holds every
lane key from vblank 2495), gamescope headless 90 Hz, scale 3, `EMOTIONALSENSE_HFPS_LOG_ALL=1`. A long note is three units of the note texture: a cap at each end and a body quad between them.
The game **clamps the body quad at the edge of the lane**: while the note enters, its top stays at y = 0 and only the bottom edge moves
(`0..17`, `0..21.75`, `0..26.5` in 480x272 pixels, a lane step of 4.67 per vblank); when the head is held or goes past the line, its bottom stays at 207
and only the top edge moves. So the quad's size changes every vblank, its `key` (size included) never matches the frame before, and the second pass of 42e2 (size within 0.6 px) does not either.
The body then has no step: it repeats (the edge that moves is up to 2 vblanks behind its own cap, which does move), or, as an "effect" (size changed), it is drawn between the frame before and
the journal, one vblank late. Hypothesis 1 of the plan (a head paired with a tail) did not happen: the sizes of the pieces of one note are different enough; hypothesis 2 is this one, with the correction that
the clamped edge does not go past the line, it stays where it was; hypothesis 3 (a texture change) did not show in the journal. Capture of three presents (`EMOTIONALSENSE_HFPS_SHOT_EXTRA=both`, vblank 2512) before:
the body's moving edge sat 5.25, 3.66 and 2.57 px (480x272) off the position of the real frames, the cap beside it at 0.5 to 1 px.

**Fix** (`psprecomp/src/hfps.c`, `hfps_plan` and `hfps_vtx_dy`; `vk_present_impl.h`):

- A unit left without a match after the two passes, of the same texture and state and the same columns as a unit of the frame before, with one edge exactly where it was (0.05 px) and the other a lane step on, is a **grower** (`grow` 1: the top edge
  moves, 2: the bottom edge moves). It is a lane unit (`sy` = the step) and only the vertices of its moving edge are shifted at a present; the top edge never goes past the bottom one. Its texture coordinates stay, so the quad stretches by at most one step.
- A unit that is **new in this frame**, enters at the top (y0 up to 12 px) and has the texture and state of a unit that moved with the lane in the same frame, moves with the lane too (it sat still in its first frame while the rest moved).
- `EMOTIONALSENSE_HFPS_GROW=0` brings back the 42e2 planner for comparing. The log `U` lines got a last field, `grow`.

**Measure.** `scripts/measure_hfps_units.py <hfps.log>` draws every unit in the lane columns at phase 1 as the presenter does and compares it with the same unit of the next real frame (edges within 12 px of each other; vblanks 2380..3120, which holds the long notes):

| route | | units of the note texture | off by more than 1 px | of those, not moved by the lane model | all units in the lane columns off by more than 1 px |
|---|---|---|---|---|---|
| no key held | 42e2 (`HFPS_GROW=0`) | 689 | 156 (22.6 %) | 152 | 219 of 9029 (2.43 %) |
| no key held | 42e3 | 690 | **19 (2.75 %)** | **6** | 81 of 9045 (0.90 %) |
| every lane key held | 42e2 | 689 | 157 (22.8 %) | 154 | 270 of 9192 (2.94 %) |
| every lane key held | 42e3 | 689 | **21 (3.05 %)** | **7** | 132 of 9212 (1.43 %) |

What is left in the note texture is the first one or two frames of a body that enters at the top (a unit 1.5 px tall at y 0, whose first step is not the lane's: `0..1.4`, then `0..1.6`, then `0..6.1`), 5 px for one frame at the very top of the picture.
Capture of the swapchain (`scripts/measure_longnote.py`: the edges of the 4th lane's strip in each shown image against the edge the two real frames put there, the real step per edge): 29 edges without a key held, 1 above 1 px (5.12 px before, 1.29 px after;
the 1.29 is a cap's lower edge, the game's own jitter of 0.7 px rms is the same size), 21 with the keys held (7 above 1 px, worst 4.06 before; **none after, worst 0.96**, edges above 180 px left out: the held head's glow rises above the line).
The lane of the other route (`gameplay_fast`, no long notes) is the same to the unit (28660 units, 3 off by more than 1 px before, 2 after: the planner there is not touched).
Phase (`scripts/measure_phase.py --skip 1500`) on all four long-note runs: **0 raw presents in the motion, 0 steps back of T**, as in 42e2 (the raw presents in `reason not-ready` / `repeat` are the pauses between rows, 17.6 % in both).

**Not measured / limits.** The Deck itself; hand-played long notes (the keys are held all at once, so the "released early" case, where the body vanishes before its end, was not tried); a long note under the speed steps; other songs (only "Leave me Alone"); a long note whose body is clamped at the bottom while it is *not* held (the 207 clamp
is read from the previous frame, not known: the first frame of it is a lane step off, then it holds). In the combo digits (x >= 270, y 49..81), a unit matched by the lane model and off by 8.7 px in a handful of frames, in 42e2 and 42e3 alike: not touched.

**VRR under gamescope when Steam starts the game (small extra).** The Deck's `renderer.log` said `GAMESCOPE_VRR_ENABLED=-1 (absent)`. gamescope 3.17 with `--xwayland-count 2` (the Steam layout: the client on the primary Xwayland,
the games on the second, `STEAM_GAME_DISPLAY_0`): with no client window on the second server, `xprop` shows the `GAMESCOPE_VRR_*` properties on the primary's root (`DISPLAY`) and **none** on the second's.
The game launched on the second server by hand did read them there (`1/0/0` with `--adaptive-sync`, headless), so they appear on it once a client is connected; whether the Deck's log was taken before that, or the Deck's gamescope puts them
on the primary only, is not known from here. `probe_gamescope()` (`window.c`) now looks at the other X displays of the session (`:0` to `:9`, only sockets in `/tmp/.X11-unix`) when the game's own root has none, and the log line says
`from :N`. That fallback was only compiled and run on the path where it is not needed; no Steam session was available. On the Deck OLED (no VRR in the internal screen) the answer is the same either way.

## Round 0.3.1: the lateral (purple) long notes of 3.2T, 4.2T and 6.2T

**Symptom** (Deck, 0.3.0): ordinary long notes are right, but the purple lateral ones (the analog stick left or right) have a tail that sometimes jumps.

**Route and method.** `scripts/mode_42t_stick.script` and `scripts/mode_62t_stick.script` (PLAY MODE SELECT, first song; LT and RT held in turn from vblank 2300, so the lateral long notes are held; the life poked to full so the song is not cut by a game over;
not used by `check_scripts.sh`). gamescope headless 90 Hz, scale 3, `EMOTIONALSENSE_HFPS_LOG_ALL=1`; `scripts/measure_hfps_units.py <log> --x0 300 --tex 08a4be70` (4.2T; 6.2T: `--x0 0 --tex 08be1fe0`) draws each unit at phase 1 and
compares it with the next real frame, as in 42e3. A lateral note is the same three-unit shape as a lane note (a 2 px cap at the top, a body quad, a 2 px edge and a 9 px head at the bottom) in its own texture, at x 311..378 (and 101..168 in 6.2T).
3.2T was not measured: its route (`speed_play_32t.script`) did not reach a song within the frames I ran with the stick script.

**Two causes, measured in the planner (`hfps_plan`):**
1. **A new cap took another note's match.** The tail cap that enters at the top has the same `key` as the 2 px edge at the bottom of the note already on screen, and it comes first in the list; its only candidate was that edge, 59 px away (inside `MAX_STEP`), so it took it. The edge that really moved then had no match, stood still for a vblank and jumped 4.5 px (`vblank 3330` of the log: `3.0..5.0` and `66.6..68.6`, both `lane 0`). In a lane with many notes there is always a nearer unit of the same key, so this only shows with the lateral notes, which are few. Now the matcher sweeps four times, key then loose, each first with candidates whose error against the three hypotheses (still, the lane's step, the unit's last step) is at most 16 px, then with any; the entering cap is left without a match and becomes a newborn lane unit (it enters at the top with the texture of a unit that moved).
2. **The body reaching the bottom clamp.** The game clamps the body at y = 207 (`line_y + 8`, or the `y1` the held bodies of the frame before sit on). In the frame the body gets there its size changes by 1 or 2 px (not 0.6), nothing matches, and its top edge (the tail) stood still for a vblank (5 px at the end of it); in the frame before, it was extrapolated by both edges past the clamp (the bottom drawn up to 3.9 px under the lane's edge). Now: a unit at the clamp whose top moved by the lane's step is a `grow` 1 (the top moves, the bottom stays) even if its bottom came a full step; a tall lane unit that would cross the clamp within the vblank is `grow` 3 (both edges move, the bottom stops at `capy`, `hfps_vtx_dy`); a body that has just grown to span the lane (top at 0, bottom on the clamp) does not move until its tail comes in.
`EMOTIONALSENSE_HFPS_V031=0` turns both off (the 42e3 planner). Unit tests in `psprecomp/tests/test_hfps.c`.

**Measured** (units of the lateral texture drawn by the plan against the next real frame, 2 runs per version and mode; "bottom" = within 8 px of the lane's bottom edge, "top" = entering within 8 px of the top):
| mode | version | units | off by more than 1 px | bottom | top (entering) |
|---|---|---|---|---|---|
| 4.2T | 0.3.0 (`V031=0`) | 2003 | 70 (3.5 %) | 38 | 31 |
| 4.2T | 0.3.1 | 2006 | **49 (2.4 %)** | **20** | 29 |
| 6.2T | 0.3.0 | 1685 | 53 (3.1 %) | 25 | 28 |
| 6.2T | 0.3.1 | 1680 | **45 (2.7 %)** | **15** | 30 |
Not moved by the lane model (a unit that stood still while its match moved), per run: 4.2T 15 and 11 before, 6 and 7 after; 6.2T 12 and 12 before, 10 and 9 after. The 4B route ("Leave me Alone", `freestyle_4b_long*`), same measure as 42e3 (x >= 270, vblanks 2380..3120): no key 82 before and 76 after of ~9040 units, keys held 132 and 127 of ~9200; `gameplay_fast` (no long notes): 1 and 2 of ~19760 (the 2 are a tall unit of the gauge, `lane 0`, which the planner does not touch); `measure_phase.py --skip 1500`: 0 raw presents in the motion and 0 steps back of T, in all the routes.
What is left: the first frame or two of a note that enters at the top (the three units are new, the texture state has never been seen, so there is no lane unit to copy: 4.5 px for one vblank; a rule "anything new at the top moves" would also move HUD pop-ups, so it was not made), the frame the tail leaves the clamp (the top edge goes from 0 to 1..4 px and nothing in the frame before says when), and the 2 px edge of the head that disappears at the clamp (the measure matches it with the next head, an artifact of the measure).

## Round 0.3.1-b: the bar line "jumps" as it enters at the top

Report (Steam Deck, slow-motion video): the white bar line goes down smoothly but "jumps" when it appears. Measured (`gameplay_fast`, gamescope
headless 90 Hz, scale 3, `HFPS_LOG_ALL`): the bar line is one unit of the texture `08b88bc0` (128 x 1 px across the lane, columns 176..304); the
lane's cap rule of 42e3 ("a new unit at the top with the texture of a unit that moved with the lane in this frame") finds nothing, because the bar line
is the only unit of its texture on the lane (the other pieces of that texture, the separators and the side strips, are still). So its first frame
had `lane 0`, sat still for a whole vblank and the next frame was 4.75 px lower: every one of the 8 bar lines of the run (8 of 8, 4.75 to 4.81 px
from the next real frame; the first one is often still clipped above the screen, y1 < 0, and then it appeared 4.75 px late).

Fix (`hfps_plan`): the signatures (texture and state, columns, height) of the lane units shorter than 16 px are remembered for 600 plan calls
(~10 s); a new unit at the top (y0 up to 12 px, or just above it down to -12 px) with a remembered signature moves with the lane from its first
frame. Narrow in columns and height so a HUD pop-up with the same texture is not moved (the old same-frame rule stays as it was). The bodies
(tall, of varying height) are not remembered. `EMOTIONALSENSE_HFPS_V031B=0` turns it off. Unit test in `psprecomp/tests/test_hfps.c`.

Before / after (`measure_hfps_units.py --tex 08b88bc0 --x0 176 --from 800 --to 1800`, units more than 1 px from the next real frame): 8 of 10372
(worst 4.81 px) to **0** (worst 1.00 px, the HUD's own 1 px bobbing; the bar line's worst 0.23). All columns of the same run: 65 to 57 (the eight).
By capture (`HFPS_SHOT_EXTRA=both`, 3 presents per run, the bar line found in each image of 480x272 by its row, in `~/.cache/r031b`): before, raw frame of the first
appearance at y 2.83 and the presents after it at 2.81 (still, phase 1.4 and 2.1) and then the next real frame at 7.17 (jump of 4.4); after, a first
frame at y 1.5 shown at 9.19 at phase 1.645 (1.5 + 1.645 x 4.671 = 9.18), and one invisible in the raw frame (y1 < 0) shown at 8.44 at phase 2.1 that
the next real frame confirms (3.5 + 1.78 x 4.671 = 11.8 shown 11.81). Side long notes, same routes and the other changes (V031B=0 against 1, one run
each): 4.2T lateral texture 27 to 20 of ~1000 units, all columns 271 to 235 of ~78700; 6.2T 11 to 8 of ~437, all columns 367 to 254 of ~91000;
0 steps back of T in both. (The laterals' difference comes from the bar line too: it crosses the lane in every mode.)

## Checking the Windows build with the kit's compiler (round 0.3.1)

The CI job `mingw` builds with the distro's gcc-mingw, whose headers still declare `usleep` and `strcasestr`; llvm-mingw (the kit's compiler, `release.yml`) does not, and 0.3.0 failed on both Windows jobs. `scripts/check_win_syntax.py`
downloads the llvm-mingw of `release.yml` (`LLVM_MINGW` and `LLVM_MINGW_UBUNTU_SHA256`, the ubuntu-22.04 x86_64 build of the same release, sha256 checked, cached in `~/.cache/es-llvm-mingw`) and runs `-fsyntax-only` over the 44 sources the kit builds
(`runtime_sources` + `game_sources` of the manifest: `psprecomp/src`, `psprecomp/src/hle`, `game/`) with the kit's defines and flags, for `x86_64-w64-mingw32` and `aarch64-w64-mingw32`; SDL2 and FFmpeg headers are the ones `install-deps-mingw.sh` fetches. Both triples: 44 of 44 compile, 20 s with the download cached.
With the old `usleep` line put back in a copy (`--root <copy>`) it fails: `call to undeclared function 'usleep'` in `vk_present_impl.h`, exit status 1.
