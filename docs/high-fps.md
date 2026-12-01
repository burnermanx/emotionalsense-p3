# High frame rate (`--high-fps`)

`--high-fps off|on` (`EMOTIONALSENSE_HIGH_FPS`, launcher "High frame rate"; default **off**). The game keeps running at the PSP's
59.94 Hz: its logic, its audio, its input timing, its judgment windows and its score do not change. What changes is the
presentation. On a screen faster than 60 Hz (75, 90, 120, 144, 240) the presenter draws the frame **again at every refresh**
between two guest vblanks, with what moves shifted to where it will be at that moment.

It is **extrapolation, not interpolation**: no frame is held back waiting for the next one, so there is no latency added. The
frame shown at a refresh is the last real frame, moved on by (time since it) x (its speed).

## What moves, and how it is found

**The lane (notes and bar lines).** The game draws the lane with ordinary draws of a sprite batch, not a marked block, and the
texture addresses change between runs (`08b88cf0` in the study, `08b88bc0` in the implementation), so the lane is not found by
address. It is found by what it does: at each publish the renderer matches the draws of the frame against the frame before
(same texture, state, size and texture coordinates, nearest step first), and a unit that moved by the lane's speed is a lane unit.
The speed comes from the game (`game/hfps.c`, read at the publish so a tempo change or the easing of the speed shows at once):

    vy = judge+0x20 (current BPM) / 60 x 51.6 x lane+0x1944 (current speed) / 59.94      pixels of 480x272 per guest vblank

(`51.6` is the measured px per beat at speed 1, 51.5 to 51.7 on two songs; the formula gives 3.587 on a 114 BPM song at 2.5 and
the same on a 196 BPM one at 1.2755, as measured). A lane unit is shifted by `vy x phi`, where `phi` is the time since the frame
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

Round 42b: on a FIFO swapchain the presenter has no clock of its own. The present call (two images) is held to the screen's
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
