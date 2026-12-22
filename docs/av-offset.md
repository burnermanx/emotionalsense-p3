# Audio and video offsets (round 67)

Two calibration options in whole milliseconds, default 0 (the game's behaviour, nothing written):

| Option | CLI | Environment | `launcher.json` | Range |
|---|---|---|---|---|
| Audio offset | `--audio-offset` | `EMOTIONALSENSE_AUDIO_OFFSET` | `audio_offset` | -200..500 |
| Video offset | `--video-offset` | `EMOTIONALSENSE_VIDEO_OFFSET` | `video_offset` | -200..200 |

An invalid value logs one line and is 0. Both also apply to MISSION (they compensate the device).

- **Audio, positive: notes and judgment later** (for sound that arrives late). The background music starts on its own
  and does not move. The judgment windows do not change.
- **Video, positive: notes and bar lines drawn earlier** (for a screen that shows them late). Tick and judgment are unchanged.

## How (`game/av_offset.c`)

The object at `[scene+0xC]` (the "judge") is also the score player. Offsets in it: `+16` (double) clock ms not yet turned
into ticks, `+24` (double) ms of one tick, `+40` (double) tick with its fraction, `+48` (u32) tick.

- **Audio.** After the song start (`ES_FN_SOUND_START_A`), `+16 = -offset`: the update adds the clock delta to `+16` and only
  makes ticks while it is positive, so a positive offset holds the score and a negative one makes it jump ahead on the first
  update (the events in between are all processed). The resume from pause goes through the same function (return address
  `ES_RA_SOUND_RESUME`) and zeroes `+16`; a pending (negative) delay is put back.
- **Video.** Around the draw of the notes (`ES_FN_SCORE_DRAW`), `+40`, `+48` and the lane's copy of `+40`
  (`[judge+0x55C]+0x1920`, which places the bar lines) are shifted by `offset / [+24]` ticks and then restored. `+40` places the
  notes, `+48` only decides which notes are in sight. All other readers run in the update, on the same thread.

`docs/calibration.md` measures both by tapping.

## Editions

All six have the addresses (`game/editions/<key>.h`); the draw, the resume return address and the functions that write and read the
lane's copy match kr100's by identical code.

## Known limits

- The in-game menu steps by 5 ms (the launcher PC too); any whole number can be set on the command line or in `launcher.json`.
- Android: "Restart the game" starts the game with the same extras, so a value changed in the in-game menu applies the next time the
  app's launcher opens the game (as every restart option there already does).
- With High frame rate on, the extra frames stop a unit at the judgment line when it is crossing it; a unit already below the
  line keeps moving (`psprecomp/src/hfps.c`, `hfps_shift`). With a positive video offset every note not yet judged crosses the
  line, so it can hold there for part of one guest frame. From reading the code, not measured.
- With a positive audio offset the first frame of the song and of a resume during the delay shows the elapsed tick at 0 and the
  following ones below 0, until the delay is over.
