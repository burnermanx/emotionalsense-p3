# Guided audio and video calibration (rounds 69 to 71)

The player taps along to a metronome, then to notes in silence, then plays a short test song, adjusts and saves or discards.
The result goes to `audio_offset` and `video_offset` (`docs/av-offset.md`). The flow is the one of emotionalsense-metro.

**Entries:** the "Calibrate audio and video" row of the Audio tab (in-game menu, PC launcher, Android app), `--calibrate`, or
`EMOTIONALSENSE_CALIBRATE=1`, and a one-time offer after a preparation (below). All of them open the calibration menu, on the
first title screen, or on a new player's name screen when there is no save yet (no `ms/PSP/SAVEDATA/*/SD.BIN`).
RecompLauncher cannot show it as a button (its schema's `actions` only open or clear a folder); there it is in the game's menu.

**Offer:** once ever, after a preparation that worked (and after the texture pack offer, or the pack's build), the PC window
and the Android app ask "calibrate now or later". Either answer sets `calib_prompted` (PC: `launcher.json`; Android: a
preference). It is state, not an option. On Android it waits until the game can open (after "Install Module"). Never in the
command line.

## Screens (`game/calib.c`)

| Screen | Rows | |
|---|---|---|
| Menu | full calibration, audio only, video only, test the current values, reset to zero, exit | cancel closes |
| Instructions | before each stage | OK starts, cancel goes back |
| Result | audio, video, test again, back to the menu, save, discard | left/right 5 ms, L/R 1 ms; cancel discards |

"Audio only" and "video only" go to the result and leave the other value alone. "Reset to zero" goes to the result and writes
nothing until "Save". A grey value was not measured in this run; the note "not enough presses" shows only for a stage that ran.

## Stages

| Stage | Sound | Notes | Measured |
|---|---|---|---|
| Audio | clicks every 500 ms | none | `audio_offset` = median of (tap - beat), on the judgment clock |
| Video | silence | one lane, every 500 ms; any tap hits the note, so the game shows its judgment | `video_offset` = median of (tap - note) |
| Test | an original song, the game's most common keysound on the notes and alone on each bar | 4 lanes | average error with both values applied (shown, not saved) |

4 warm-up beats, 16 counted taps, outliers past max(45 ms, 2.5 MAD) dropped; with fewer than 4 taps the value is kept.
The audio stage clicks until 16 taps: the song's music ends at about 114 s, so at 100 s the stage starts over and keeps the
taps. The video stage has 24 notes and ends after them.

**START** ends the stage with what was tapped (a measuring stage needs 4 taps, else it goes on; the test goes to the result).
**SELECT** or Esc drops the stage and goes to the result. Android shows both buttons on screen, plus one big
tap button on the left in the measuring stages, and the menu and result rows are tapped directly (-5, -1, +1, +5 on the value rows).

## What runs in the game

A real CLASSIC 4T stage of song 0x12, entered and left by the host:

- **Chart:** rewritten in memory in a wrap of `ES_FN_CHART_PARSED`, after the parse and before the note list is built.
- **Sound:** the decoded frames of the song's music are overwritten with `game/calib_song.c`, so the clicks take exactly the
  path, buffers and latency of the music.
- **Leaving:** every scene change the stage asks for (`ES_FN_SCENE_REQUEST`) goes back where the calibration was opened, so there
  is no result screen and nothing is saved. Life is held full. The song list entry, play mode and style are put back.

The video stage measures the real draw and present path because the notes are drawn by the game's own stage and go through the
normal renderer and present, with the player's video options; the tap goes through the same pad path as in a song.

## With no save

The calibration opens over the name screen (the boot scene, state 2 of its object at +0xC, and no SD.BIN). A stage returns to
the boot scene, so the warnings play again and the name screen comes back: about 8 s between stages. No save is created; the
profile is created afterwards as usual.

## Where the music starts (ATRAC3+)

A decoded ATRAC3+ stream does not start with the music: the first samples are the encoder's offset (second word of the RIFF
`fact` chunk; in the 12-byte form, the third word minus 184) plus the codec's 368, and a PSP never delivers them. Since round 70
the HLE (`game/atrac_skip.h`, `game/hle_djmax.c`) does the same: the first `sceAtracDecodeData` drops the whole frames and
returns the short rest, and positions count from the music's first sample. The value differs per song: the four headers read in
full give 3859 to 4254 samples (87 to 96 ms), all equal to `total_frames * 2048 - total_samples` (no padding at the end). By
that formula, other logged songs go down to 2884 (65 ms).

The source for "a PSP skips it" is PPSSPP's `sceAtrac` (read for behaviour, no code copied; 1.20.4 measured: the title music's
first call returns a short block and the game advances its buffer by exactly that). Not measured on hardware. 2.0.2 has the
same arithmetic and fixes which part of the half frame is copied; this HLE copies the right part.

Video (PSMF) audio shares the decoder but not this path, and was not changed.

The calibration's sound is written over the music from its first sample, so the measured `audio_offset` is the device's own
latency. The range stays -200..500: Bluetooth and some phones are past 300.

Not explained: the beat onsets of the two songs measured (114 and 140 BPM) fall about 25 to 40 ms after the beat grid counted
from the music's first sample (the same estimator reads the calibration's click 5 to 7 ms early). No constant is applied.

## Known limits

- The stage takes a fraction of a second to load and the game does not read the pad meanwhile: a button tapped and released
  within that time is not seen, so a SELECT there does not stop the stage (Esc is latched and does; a press still held is seen).
- Android's Back button is not routed to the game; leaving the app that way saves nothing.
- With no save, each return from a stage replays the boot warnings.

## Test aid

`ES_CALIB_AUTOTAP=<audio ms>[,<video ms>[,<skip>[,<max>]]]`: a synthetic player that presses, through the pad path, that late
after what it "hears" (the clock of the decoded sound) or sees. The measured values should be `<audio ms>` and `<video ms>`, and
the test stage's error about 0, within a frame. `<skip>` audio clicks go by untapped first; after `<max>` counted taps it stops
(0: no limit). Use the real clock (not `EMOTIONALSENSE_CLOCK=virtual`).
