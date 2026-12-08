# Android: touch control by gestures (round 62)

Three styles, one setting: the switch at the top of the game screen cycles PAD -> MIXED -> GESTURES, and "Touch control" in the
Android launcher shows and sets the same value (the word is kept in `<files>/touch_style.txt`, a file because the game runs in another
process and SharedPreferences are not shared between processes; `TouchStyle` in `TouchTable.kt`). Android only: nothing of this goes into the
PC launcher, `launcher.json` or `recomplauncher.json` (the user's explicit exception to the new-option rule; its texts follow the system language like the rest of the Android app, see `docs/android-i18n.md`).

| Style | Outside a song | In a song |
|---|---|---|
| PAD | the on-screen pad, unchanged | the same pad |
| MIXED (default) | the PAD | the touch keyboard below; PAUSE and GAME OVER go back to the PAD |
| GESTURES | gestures and taps (below) | the touch keyboard |

The gear stays in every style; MIXED and GESTURES add a START button at the top (pause) while the pad is not on screen.

## What the overlay reads from the game

`GameActivity.nativeGetTouchContext()` (`game/host.c`, next to `nativeSetTouchState`) returns one `Int`: bits 0-7 scene (`psp_scene_now()`),
8-11 key mode (`ES_STYLE_BYTE`: 0 4T, 1 6T, 2 3.2T, 3 4.2T, 4 6.2T), 12 playing (`djmax_playing()`), 13 paused (`djmax_song_paused()`:
PAUSE, GAME OVER), 14 the edition confirms with cross (`djmax_confirm_cross()`), 15-16 a host dialog is open (1 the yes/no box, 2 the options; `es_exit_dialog_kind()`). The overlay polls it every 50 ms on the UI thread, only in
Gestures mode, and logs a line when it changes: `overlay: ctx scene=1 style=0 playing=false paused=false cross=false dialog=0`. A module older than
the app has no such function: the call fails with `UnsatisfiedLinkError`, which is caught, and the overlay keeps its last context.

"Confirm" and "back" follow `cross`: the confirm button is cross where the edition confirms with cross (US editions by default), else circle;
back is the other. The Android app only forces `EMOTIONALSENSE_CONFIRM=circle` for the texture dump run (`applyDumpEnvironment`); a normal
start passes `--confirm` from the launcher option (default `auto`: by system language), so the American editions are right.

## Gestures and taps (outside the song)

| Screen | Swipe | Tap | Back arrow |
|---|---|---|---|
| title, PLAY MODE SELECT (scene 1) and screens not listed | the direction key of the swipe | confirm anywhere | bottom left |
| song list (scene 2) | direction keys | the disc: confirm; the yellow arrows: left/right; L1, R1 at the top right: L, R; the SELECT strip: SELECT | top left |
| PAUSE, GAME OVER (paused) | direction keys | the speed frame's L1/R1: L, R; elsewhere: confirm | top left |

Limits (constants in `TouchControlsOverlay.kt`, each with its reason): swipe 40 dp, tap slide under 16 dp, tap shorter than 350 ms, one-shot
press 67 ms (4 game frames at 59.94 Hz, at least 50 ms so the game sees both edges). One gesture is one press; a swipe fires as soon as it
passes the distance, a tap fires on release. The areas are in PSP coordinates in `TouchTable.kt` and are mapped to the view through the
rectangle where the 480x272 picture is shown (fitted, centred).

## Dialogs the host draws (exit, restart, options)

`game/exit_dialog.c` (Android only, `#ifdef __ANDROID__`): `nativeHostDialogTap(x, y)` takes a tap in 480x272 frame units, picks the row,
tab or answer by the same geometry the dialog is drawn with, and asks for a button press that the dialog's own pad filter ORs in for 3 reads
(confirm, left/right, L/R): the dialog runs its keyboard logic on it. Yes/No: a tap on the bar chooses and confirms. Options: a tap on a tab
switches it, on a row selects it, on the left half of the value (or its left arrow) steps down, on the right half steps up, on the name of
"Keyboard", "Restart" or "Open the launcher" acts. Swipes up/down/left/right are the direction keys, as everywhere. On the title, the hint
"Press SELECT for options" (top left) is a SELECT button. The game's own "Return to game title?" box is not host-drawn: a tap there only
confirms what is selected (Yes), a swipe moves the choice.

## The touch keyboard (in the song)

Large **rectangles** (no symbols, only colour: grey at the two low tips, blue for the tall middle key) in the two strips beside the lanes (PSP x
below 170 and above 310; the 4T lane measured 176..306). Three slots per side as a triangle, `KEY_GAP_DP` apart: left side left / up / right, right
side square / triangle / circle. Only the keys of the mode appear:

| Mode | Keys | How it was measured |
|---|---|---|
| 4T | left, up, triangle, circle | mashing each button through a whole song: only these four scored |
| 6T | all six | five of six scored alone, the sixth (left) scored in the group of the left three |
| 3.2T | all six (three lanes, each reached from both sides) | all six scored alone |
| 4.2T | as 4T | the game's own text says "4 buttons and analog stick"; left and circle scored |
| 6.2T | all six | circle alone and the right group scored; the rest not measured |

Never read as a note in any mode: down, cross, L, R. The measurement is a script that mashes one button for the whole song
(`EMOTIONALSENSE_TRACE_SCORE`, sum of the judgments): weak where a chart has no notes on a lane, so 4.2T and 6.2T are partly taken from the mode's text.

**Between keys.** By geometry only: a finger on a key presses that key; in the **gap** between two neighbouring rectangles (the point lies
between them: its distances to the two add up to the gap) it presses both; where the gaps meet, all three (if the mode uses three); anywhere
else nothing. Each finger's set is recomputed on every move, so a finger dragged from one region to another changes the set like a physical
key, fingers are independent (multitouch, no limit), and a lift or cancel removes the finger, so a drag cannot hold a key. Sizes (dp, from the
debug log): key 85 x 116, gap `KEY_GAP_DP` = **24** (first 52 up-down and 61 left-right, then closer at the user's request). The debug build draws
the regions (orange where a gap presses two keys, magenta for three).

**Stick (.2T only).** The left strip is yellow. A finger starting there is a key (or nothing, on empty ground); when it slides more than 24 dp
sideways it becomes the stick (its keys release) and the stick X follows its slide, full at 90 dp (measured: ax 164 -> 235 over a 152 dp slide).
A finger that has only just touched shows the key for a few frames before the slide passes 24 dp. One finger at a time is the stick. The 2T
lanes of the game sit under the strips in these modes (the picture is wider), which the keys and the yellow area cover.

## Not proven with `adb shell input`

`input tap`/`swipe` make one finger at a time: multitouch, a drag with another finger held, and the feel of the stick are for hand testing.
