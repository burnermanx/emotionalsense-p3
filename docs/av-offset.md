# Audio and video offsets (round 67)

Two calibration options in whole milliseconds, default 0 (the game's behaviour, nothing written):

| Option | CLI | Environment | `launcher.json` | Range |
|---|---|---|---|---|
| Audio offset | `--audio-offset` | `EMOTIONALSENSE_AUDIO_OFFSET` | `audio_offset` | -200..500 |
| Video offset | `--video-offset` | `EMOTIONALSENSE_VIDEO_OFFSET` | `video_offset` | -200..200 |

An invalid value logs one line and is 0. Both also apply to MISSION (they compensate the device).

- **Audio, positive: notes and judgment later** (for sound that arrives late). Only the player's notes move. The music and
  the score's own sounds stay together. The judgment windows do not change.
- **Video, positive: notes and bar lines drawn earlier** (for a screen that shows them late). Tick and judgment are unchanged.

## How (`game/av_offset.c`)

The object at `[scene+0xC]` (the "judge") is also the score player. Offsets in it: `+24` (double) ms of one tick, `+40`
(double) tick with its fraction, `+48` (u32) tick.

- **Audio.** In the wrap of `ES_FN_CHART_PARSED` (the chart is parsed, the judge's note list not yet built), every note of
  tracks 1..16 (side tracks and lanes) is moved by the offset, converted to ticks through the chart's tempo events; long
  notes move both ends. Draw, judgment and expiry follow. Track 17 (the music) and 18 up (sounds that play alone) are not
  touched, so they stay with the music, which starts by itself. The list is built again from the same chart on a seek, so
  a moved event is marked in its last word. The bar lines are moved in the draw (below).
  Until round 72 the whole score clock was held back instead, which also delayed the automatic sounds against the music.
- **Video.** Around the draw of the notes (`ES_FN_SCORE_DRAW`), `+40`, `+48` and the lane's copy of `+40`
  (`[judge+0x55C]+0x1920`, which places the bar lines) are shifted by `offset / [+24]` ticks and then restored. `+40` places the
  notes, `+48` only decides which notes are in sight. All other readers run in the update, on the same thread.

`docs/calibration.md` measures both by tapping.

## Keysounds: on the buttons or with the music

`--keysounds`, `EMOTIONALSENSE_KEYSOUNDS`, `launcher.json` `keysounds`: `buttons` (default, the original) or `music`. With an
audio offset the sound of a note played on a button leaves the song; `music` takes it off the buttons.

In the same wrap of `ES_FN_CHART_PARSED`, before the notes move and also with offset 0 (`game/keysounds.h`): the sounding
notes and the volume events of each track 1..16 are copied, at their own ticks, to one empty track of 18..63 (one each: a
track has one voice), and the note the judge keeps is made silent. Draw, judgment, score, combo and Fever do not change. A
silent note is not copied again, so a Retry or a resume adds nothing.

A player has sound tables for tracks 0..20 only, picked by the word at +4 of each track's state (20 bytes each, from +72
of the player), which the game resets. So each copy carries its source track in its 5th word (`ES_BANK_MARK`), and when
the player starts `es_av_player` writes it there (the start wrap, `game/guest_patches.c`). The mark stays in the chart: a
Retry runs the parse hook again on the chart already split. The calibration's metronome (track 18) is marked the same way.
In the calibration's test stage with `music`, the notes of the test song also play by themselves. The value is read at start (a change in the options
takes a restart). Counted on the six editions: at most 16 source tracks, at least 26 empty ones per chart; a chart without
an empty track would keep those notes on the buttons and log it.

## Editions

All six have the addresses (`game/editions/<key>.h`); the draw, the resume return address and the functions that write and read the
lane's copy match kr100's by identical code.

## Known limits

- The in-game menu steps by 5 ms (the launcher PC too); any whole number can be set on the command line or in `launcher.json`.
- Android: "Restart the game" goes through the app's launcher, which reads `launcher.json` before starting the game again
  (read in the code; not run on a device in round 69).
- With High frame rate on, the extra frames stop a unit at the judgment line when it is crossing it; a unit already below the
  line keeps moving (`psprecomp/src/hfps.c`, `hfps_shift`). With a positive video offset every note not yet judged crosses the
  line, so it can hold there for part of one guest frame. From reading the code, not measured.
- The side tracks (1 and 16) are moved with the lanes: in every mode tried (4T, 6T, 4B, 3.2T, 4.2T, 6.2T) they are the
  player's. No option that makes the game play them by itself was found or tried.
- A positive offset moves the last notes toward the end of the song; 500 ms was not tried on every chart.
