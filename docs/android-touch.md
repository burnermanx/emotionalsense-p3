# Android: adaptive touch controls & Compose launcher

## On-screen touch overlay

Two layouts, configured in the Android launcher under **Controls**:

- **Adaptive (default):** curved translucent arc-sector petals adapted to each screen and key mode, styled after `emotionalsense-metro` with P3's Dark Stage & Neon palette.
- **Classic:** sculpted D-pad, face diamond, `L`/`R`/`SELECT`/`START` outside the center lane, and a 1D horizontal turntable rail.

### Gameplay layouts

- Dome-shaped curved petals pivoting from the bottom corners (matching PSP thumb ergonomics).
- Light glass translucency (~25–30% fill) during gameplay so side tracks remain clearly visible.
- **No `L`/`R` FX buttons** during gameplay (DJMAX Portable 3 has no FX mode).
- **1-thumb chord bridges** sit in the narrow gaps between adjacent petals.
- Glyphs fade out after 2.8 s (1.0 s fade), keeping clean color cues and red/blue stripes.
- **Right fan:** always shows 3 petals (`□ △ ○`) in all `.2T` modes (`3.2T`, `4.2T`, `6.2T`).

| Mode | Left fan | Right fan | Turntable rail (left hand) |
|---|---|---|---|
| `4T` | `◄ ▲` + 1 bridge | `△ ○` + 1 bridge | none |
| `6T` | `◄ ▲ ►` + 2 bridges | `□ △ ○` + 2 bridges | none |
| `3.2T` | `◄ ▲ ►` + 2 bridges | `□ △ ○` + 2 bridges | curved inner vinyl rail (`◄ ◎ ►`) |
| `4.2T` | `◄ ▲` + 1 bridge | `□ △ ○` + 2 bridges | curved inner vinyl rail (`◄ ◎ ►`) |
| `6.2T` | `◄ ▲ ►` + 2 bridges | `□ △ ○` + 2 bridges | curved inner vinyl rail (`◄ ◎ ►`) |

### Turntable rail (`.2T` only, left hand)

The curved arc nested underneath the left fan drives the PSP analog X axis (`lx = 0` left, `lx = 255` right, `lx = 128` center; `ly` stays `128`). Touching off-center engages immediately (`|pos| >= 0.14`), and dragging uses a minimal 5 dp deadzone with 22 dp elastic re-anchoring so quick reversals flip the active lane immediately.

### Manual Fever

An amber `FEVER` arc (`B_CROSS`) appears above the right fan only when `djmax_playing()` is true and Auto-Fever is inactive (for example `fever=original` or `MISSION` without an auto-fever crew skill).

### Button position (`touch_height`, `touch_side`)

`touch_height`: 0 to 25 % of the screen's height (default 0). `raise` in `TouchControlsOverlay` lifts what hangs from the bottom edge; the controls at the top and all the
sizes stay.

`touch_side`: -8 to 16 % of the width (default 0, below 0 = nearer the edges). `placeSides` moves the left and right groups, mirrored, so that both are always at the
same distance from their edge; neither crosses the middle. The pause icon and the pair of buttons at the top centre stay.

`TouchPositionActivity` (Options, Controls) shows the game's own overlay under the two sliders, in each key mode and in the menus, with a sketch of
the 480x272 picture and its lane.

### Haptics & Rendering Stability

- Four levels (`off`, `low`, `medium` [default], `high`) using `PRIMITIVE_TICK` (API 31+), `EFFECT_TICK` / amplitude one-shots (API 29+), and an ERM fallback with rate limiting.
- Keeps the CPU-drawn translucent `SurfaceView` (`setZOrderMediaOverlay(true)`) so the pad does not flicker on Adreno 512 / Android 12. Animation frames are scheduled only while glyphs are actively fading.

### Packed context (`nativeGetTouchContext()`, V2)

`GameActivity.nativeGetTouchContext()` (`game/host.c`) returns a packed `Int` with bit 17 = `1` (V2 marker):

- bits `0..3`: scene kind (`0` menu, `1` title, `2` song select, `3` gameplay active, `4` gameplay paused, `5` host confirm dialog, `6` host options dialog, `7` result, `8` mission, `9` lounge)
- bits `4..6`: key mode (`ES_STYLE_BYTE`: `0` 4T, `1` 6T, `2` 3.2T, `3` 4.2T, `4` 6.2T)
- bit `7`: `showManualFever`
- bits `8..10`: effective button style (`0` PlayStation, `1` Xbox, `2` Switch, `4` Steam Deck)
- bit `11`: `confirmSwap`
- bit `12`: `valid` (`1`)
- bit `17`: V2 marker (`1`; older modules leave it `0` and are decoded via legacy V1 fallback in `TouchTable.kt`)

`nativeOnTitle()` and `nativeOpenOptions()` power the discreet options gear bar shown only on the title screen. Taps outside buttons inside host dialogs continue forwarding to `nativeHostDialogTap(x, y)`.

## Compose launcher & Edge-to-Edge (Android 16)

`LauncherActivity` uses Jetpack Compose + Material 3 (`P3Theme.kt`, `P3ComposeUi.kt`) with `enableEdgeToEdge()`, `WindowInsets`, `windowLayoutInDisplayCutoutMode=always` (API 30+), `OnBackPressedCallback`, and the non-exported `.Relaunch` alias for clean `:game` restarts. All P3-specific features (multi-edition picker, `PBOOT.PBP` updates, AI texture pack, keymap dialog, app updater, auto-launch, and perf log export) are preserved.
