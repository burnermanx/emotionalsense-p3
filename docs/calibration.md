# Guided audio and video calibration (round 69)

The player taps along to a metronome, then to notes in silence, then plays a short test song, and saves or cancels. The result
goes to `audio_offset` and `video_offset` (`docs/av-offset.md`).

**Entries:** the "Calibrate audio and video" row of the Audio tab (in-game menu, PC launcher, Android app), `--calibrate`, or
`EMOTIONALSENSE_CALIBRATE=1`. It opens on the first title screen.
RecompLauncher cannot show it as a button (its schema's `actions` only open or clear a folder); there it is in the game's menu.

## Stages (`game/calib.c`)

| Stage | Sound | Notes | Measured |
|---|---|---|---|
| Audio | clicks every 500 ms | none | `audio_offset` = median of (tap - beat), on the judgment clock |
| Video | silence | one lane, every 500 ms | `video_offset` = median of (tap - note) |
| Test | an original song | 4 lanes | average error with both values applied (shown, not saved) |

4 warm-up beats, 16 counted taps, outliers past max(45 ms, 2.5 MAD) dropped; with fewer than 4 taps the value is kept.
START/SELECT (or Esc, or the pause button on Android) cancels at any point and nothing changes.

## What runs in the game

A real CLASSIC 4T stage of song 0x12, entered and left by the host:

- **Chart:** rewritten in memory in a wrap of `ES_FN_CHART_PARSED`, after the parse and before the note list is built.
- **Sound:** the decoded frames of the song's music are overwritten with `game/calib_song.c`, so the clicks take exactly the
  path, buffers and latency of the music.
- **Leaving:** every scene change the stage asks for (`ES_FN_SCENE_REQUEST`) goes to the title, so there is no result screen
  and nothing is saved. Life is held full. The song list entry, play mode and style are put back.

The video stage measures the real draw and present path because the notes are drawn by the game's own stage and go through the
normal renderer and present, with the player's video options; the tap goes through the same pad path as in a song.

## The ATRAC3+ encoder delay

A PSP skips the encoder delay at the start of an ATRAC3+ stream. This port's decoder HLE does not (`game/hle_djmax.c`), so the
music is heard `total_frames * 2048 - total_samples` samples late: 3759 to 4254 (85 to 96 ms) in the files measured. The
calibration's sound is written that much later too, so the delay is part of the measured `audio_offset` (a device with 280 ms
of latency reads about 376 ms, hence the -200..500 range). If the HLE ever skips the delay, saved audio offsets will be that
much too high.

Not explained: the beat onsets of the two songs measured fall about 30 to 40 ms after that delay (the same estimator reads the
calibration's click 5 to 7 ms early, already counted). No constant is applied for it.

## Known limits

- The stage takes a fraction of a second to load and the game does not read the pad meanwhile: a START tapped exactly then is
  not seen (Esc is).
- Android's Back button is not routed to the game; leaving the app that way saves nothing.

## Test aid

`ES_CALIB_AUTOTAP=<audio ms>[,<video ms>]`: a synthetic player that presses, through the pad path, that late after what it
"hears" (the clock of the decoded sound) or sees. The measured values should be delay + `<audio ms>` and `<video ms>`, and the
test stage's error about 0, within a frame. Use the real clock (not `EMOTIONALSENSE_CLOCK=virtual`).
