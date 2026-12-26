# Button symbols and the 2T triggers (round 36)

Two options that are about the controller, not about the game's rules.

## Button symbols: `button_style` (`EMOTIONALSENSE_BUTTONS`, `--buttons`)

`auto` (default) | `playstation` | `xbox` | `steamdeck` | `switch` | `keyboard`.

| Style | cross (bottom) | circle (right) | square (left) | triangle (top) | letters |
|---|---|---|---|---|---|
| playstation | cross | circle | square | triangle | the game's own symbols |
| xbox | A | B | X | Y | A green, B red, X blue, Y yellow |
| steamdeck | A | B | X | Y | white |
| switch | B | A | Y | X | white |

The game draws PlayStation symbols as sprites inside UI atlases. The renderer repaints the **uploaded copy** of those textures (nothing is
written anywhere) following rules that are numbers only (`k_glyph_rules` in `game/hle_djmax.c`: texture key, size, square, the symbol it shows,
`rot`); the letters A, B, X, Y are rasterised by code (`glyph_paint` in `psprecomp/src/render_vulkan.c`, strokes in a unit square on the glyph's
own dark disc, in the glyph's rim, nothing from a font or from the game). `psprecomp` knows nothing about DJMAX: the host gives it the rules and,
per original symbol, a look (`psp_glyph_map`: a letter and a colour, or the symbol to show). The texture cache keys carry the map's id, so a change
of style (or of the confirm swap) re-uploads only the affected textures. Only the Vulkan renderer does this; the software renderer shows the
PlayStation symbols (the option's hint says so).

### Composition with the confirm button

A prompt shows the button that runs its action. With "cross confirms" the menus swap circle and cross on the sceCtrl value (outside a song only), so the
game's "circle = OK" prompt is run by the physical cross: its disc shows the **cross position's** symbol of the style (A on Xbox, B on Switch).
`game/button_style.h` is that table (`bs_resolve(style, swap, symbol)`), `launcher/es_buttons.py` the launcher's copy, and both have a test of all
combinations (`game/tests/test_button_style.c`, `launcher/tests/test_buttons.py`: 5 styles x 2 confirmations). The map is recomputed every vblank
(`djmax_buttons_tick`) from the style and from "is the swap active now" (a menu, not a song).

### Positional input

SDL's game controller maps by *label* on a Nintendo pad (its A is the right button). The game and the launcher set
`SDL_GAMECONTROLLER_USE_BUTTON_LABELS=0` before the init (a value in the environment wins), so the bottom button is always the PSP cross, which is
what the table above (and the Switch row's B A Y X) assumes.

### Auto

Follows the controller that last pressed something (the window opens up to four): `SDL_GameControllerGetType` (Xbox 360 / One -> xbox, Switch Pro and
Joy-Con -> switch, PS3 / PS4 / PS5 -> playstation, anything else -> xbox), the Steam Deck by its own ids (`28de:1205`) or, for Steam's virtual pad
(`28de:11ff`, which SDL reports as an Xbox 360), by `SteamDeck=1`. Windows (XInput) is xbox. The keyboard never changes it; with no pad yet it is PlayStation.
Under Steam Input every pad is a "virtual Xbox 360"; the real type reaches the game only when the SDL in use reads the file named by Steam's
`SteamVirtualGamepadInfo` environment variable (SDL 3 and sdl2-compat on it; the AppImage and the Windows kit carry SDL 2.30, whose support was **not
verified**). `EMOTIONALSENSE_TRACE_PAD=1` logs each controller opened (name, SDL type, vendor:product, resulting style): that is the tool to settle it on a Deck.
The launcher's pad (`es_pad.py`) uses the same classification (`es_buttons.classify_pad`, tested) and drives the footer and the hints of the Options.

### Button pills: SELECT, START and the shoulder buttons (round 36b)

Some prompts are not discs but small **pills with a word** in them. The renderer keeps the pill (shape, rim, gradient) and replaces only the word:
it erases the word's box (each row is blended between the two texels just outside the box, so a black pill and a gradient face both stay as they are)
and draws the new label from geometry (`pill_paint` in `psprecomp/src/render_vulkan.c`: bars, rounded squares, plus, minus and four stroked characters;
nothing from any maker's art or font). The rules (`k_glyph_rules`, symbols `E` SELECT, `l` and `r` the shoulders, `S` START) hold the **text box** inside the pill;
the table is `bs_pill_look` in `game/button_style.h` (and `launcher/es_buttons.py`, both tested), independent of the confirm button:

| Style | START | SELECT | left shoulder | right shoulder |
|---|---|---|---|---|
| playstation | the game's word | the game's word | L1 | R1 |
| xbox | Menu icon (three bars) | View icon (two overlapping squares) | LB | RB |
| steamdeck | Menu icon | View icon | L1 | R1 |
| switch | + | - | L | R |

Icons are white; the shoulder text keeps the dark of the game's own label. PlayStation is **no longer byte for byte the 0.1 look**: its shoulder pills read L1 / R1
(the game's art says LB / RB, which is the Xbox name); its SELECT and START are untouched. The map id is never 0 now (`djmax_buttons_tick`).

What the catalogue found (`find_glyphs.py pills <dump/all>`, 268 textures of the 20 routes):

| texture key (size) | pills | seen in |
|---|---|---|
| `a8fb042a8b1754db` (128x32) | SELECT (word box x 8, y 4, 32x7) | FreeStyle list footer "SELECT Change Trax" (not in CLASSIC stage lists) |
| `3ddbb8a994b8c554` (256x256) | left / right shoulder pills (word boxes x 20 / 138, y 5, 15x9) | list header "LB X 3.5 RB", pause menu |
| `48fb00810c9356e7`, `bf62771857f976e0` (256x128) | the same two pills, shifted by (-1, +2) | list header variants |

Left as the game draws them (reported, not changed): the title's "PRESS START BUTTON" (a sentence of body text, so START has no pill on any screen of the 20 routes: its
Menu / plus looks exist in the table and the renderer, with no rule yet); the tiny plain "L" and "R" beside the arrows of the lounge's gallery and PLAY DATA
pickers (textures `5cdd108a66d9f92d`, `66c61a264efc44a6`, `92a108fbcd642f11`: letters about 4x8 texels in a quad of their own, there is no room for "L1" / "LB" inside the quad);
the letter atlas `94c452fd2aaf0a7e` has three 16-texel button discs (cross, circle, triangle) that no captured screen draws (unreached, uncatalogued).
`find_glyphs.py pillscreens <dir> --dump <dump/all>` lists the original words still visible in 1x captures.

### Fills taken from a glyph (round 41f)

The song list's centre panel and the PLAY MODE SELECT dim are not drawn with a glyph: they stretch 3x3 to 4x4 texels from the middle of the OK disc (black)
over the screen. A rule that draws a letter there would tint them. `glyph_fill` in `psprecomp/src/render_vulkan.c` spots such a draw (UV
span up to 6 texels, 20 pixels or more on screen, inside a rule rectangle) and gives it the unrepainted copy of the texture (cache variant `gv` 2).
`scripts/check_scripts.sh` samples the panel (Xbox, and PlayStation with the confirm swap) and fails if it is not dark.

### Rules per edition (round 48b)

The rules are the edition's, not one table for all: `game/editions/<key>_glyphs.inc` is a list of rows (`psp_glyph_rule`: key, size, rectangle,
symbol, `rot`), named by `ES_GLYPH_RULES_INC` in the edition's table and included by `game/hle_djmax.c`. `kr100_glyphs.inc` is the old table moved
as it was (36 rows). Numbers only; no texel of the game is in the repository.

| Edition | File | Rows | What differs from KR |
|---|---|---|---|
| kr100 | `kr100_glyphs.inc` | 36 (27 discs, 9 pill boxes) | |
| us100 | `us100_glyphs.inc` (+ `us_discs_glyphs.inc`) | 27 discs + 7 pill boxes | 9 of the 10 disc atlases have **another key** with KR's layout (the same rectangles); circle and cross trade places in them (the US build confirms with cross); `0fba947c8ba1f2b9` (PLAY MODE SELECT) is the same texture and the same rows |
| us200 | `us200_glyphs.inc` (+ `us_discs_glyphs.inc`) | the same | the speed pill (list header, pause menu) is the texture `02abb1336968ad36` and its words are **L / R** (the US disc has LB / RB); the word box is the same |
| jp | `jp_glyphs.inc` | 26 discs + 7 pill boxes | 8 of the 10 disc atlases have another key (the KR rectangles, the JP text widths moved 1 to 5 texels in four of them); `6df8e6862296785d` and `92a108fbcd642f11` are the KR textures; circle and cross are in the KR slots (JP confirms with circle); the two pills of the pause menu and the list header read L / R as in the PSN build (`02abb1336968ad36` is the PSN texture, byte for byte); **no Yes / No atlas** at the JP title (the mode dialog has an arrow there) |

How they were found: a texture dump of each edition (`EMOTIONALSENSE_TEX_DUMP` with the routes of `scripts/dump/`, run on the edition's host with the
edition's scene pointer in the `.poke` files) and `find_glyphs.py catalog <dump> --templates <dir with the KR strip texture>` (the `--templates` option is new:
a dump of another edition may not hold the texture the templates are cut from). The rows are the KR rectangles with the symbol the US art holds there
(the nearest hit within 3 texels; the hits sit 1 texel off the KR rows because the template is cut 1 texel lower, as in KR). The US disc and the PSN
dumps give the same disc hits in the same places (`us100` and `us200` share the disc rows). Proof by capture (1x, Vulkan, dummy video, every 45 vblanks of
the routes modes, menu, option, lounge, list, studio, result_c4t, result_h62; `find_glyphs.py screens` at 0.85 and `pillscreens`): in the PlayStation
style the original discs are found 57 to 447 times per route (and 106 pill words in the list route); in Xbox, with circle confirming, **0** in
both editions; in Steam Deck and Switch **0** in modes, list, studio, result_c4t, option and lounge. Not seen on any capture: the two stored-turned
atlases (`ed12e9999bb448ed`, `c7c29da188b09e7c`), as in KR.

`scripts/check_scripts.sh` runs the button-style capture check (footer colours, panel darkness) in **every** supported edition now.

**JP (round 49).** Texture dump of the JP disc (`scripts/dump/` routes, scene pointer `0xCA72C` in the `.poke` files), `find_glyphs.py catalog --templates` for the discs and `pills` (with the SELECT and speed pill textures of another edition's dump copied beside it as templates: the JP keys differ). Proof by capture (1x, Vulkan, dummy video, every 45 vblanks, the 8 routes modes, menu, option, lounge, list, studio, result_c4t, result_h62; `find_glyphs.py screens` at 0.85): PlayStation style 41 to 449 original discs per route; **Xbox, Steam Deck and Switch: 0** in all 8. Looked at by eye: list (header L / R, footer Studio / Cancel / OK, SELECT pill), PLAY MODE SELECT, option, studio, lounge.
**A bug found on the way (round 36, fixed in round 49):** the option footer atlas (`3537fbb8378a7b0e` in KR, `ed12e9999bb448ed` in the US editions, `c02f37f2be33abf4` in JP) is stored with its text turned a quarter CCW, and the letters of the Xbox, Steam Deck and Switch looks have to be turned the other way (`rot 1`). The KR and US rows had `rot 3` (never seen on a capture before): the letters lay on their side (A as an inverted V, B as an 8). Captured before and after on the US disc, and after on KR. The title's Yes / No atlas (`66d76c818fc78d8a` / `c7c29da188b09e7c`) keeps `rot 3`: its text is turned the other way (clockwise), but that dialog was not captured in any route, so it is still unverified.

### The catalogue (`scripts/find_glyphs.py`)

Template matching of the four disc symbols over the texture dump of every route in `scripts/dump/` (276 textures) found **27 discs in 10 textures**:

| texture key (size) | discs | seen in |
|---|---|---|
| `0fba947c8ba1f2b9` (512x256) | circle, cross | scene 1 (title, PLAY MODE SELECT) |
| `3e86e26d5d754018` (128x128) | circle, cross, square, triangle in a row | scene 9 (LOUNGE) |
| `43176e9e394d6759` (512x256) | circle (RESULT "OK") | scene 4 |
| `665bed80d6445bb0` (256x256) | circle, cross ("Cancel / OK" bar) | scenes 2 and 6 |
| `66d76c818fc78d8a` (256x256) | circle, cross, text stored turned a quarter CCW (Yes / No) | scene 1 |
| `6df8e6862296785d` (128x64) | circle, cross (YES NO / CANCEL OK) | scenes 2, 4, 6 |
| `93b1446194f40cc3` (256x256) | circle, cross, square, triangle (Studio, Cancel, OK, Effector) | scene 2 |
| `838fa5df9271e5a5` (256x256) | cross, circle, square, 2 triangles (Cancel, OK, SP.Mission) | scene 6 |
| `92a108fbcd642f11` (128x64) | cross, circle, triangle in a column | scene 9 |
| `3537fbb8378a7b0e` (256x256) | cross, circle, text stored turned a quarter CCW | scene 1 (option) |

No disc is drawn in a song (the lanes have none). Checked on captures at 1x (`find_glyphs.py screens`, threshold 0.78): 20 routes sampled every 30 vblanks (3700 frames),
the PlayStation style shows 3506 disc hits; the same routes in the Xbox style with "cross confirms" show **none**. Nine routes (modes, menu, option, lounge, list, studio,
result, FreeStyle 4T and CLASSIC 6T song select; every 45 vblanks) in Xbox with "circle confirms", and in Steam Deck and Switch with both confirmations: none either; in
PlayStation with "cross confirms" the pairs are swapped (circle and cross trade places). Not seen on any capture: the two textures stored turned (`66d76...`, `3537f...`), whose
letters are turned by `rot` from the direction of their stored text, so their orientation is unverified.

`find_glyphs.py catalog <dump/all>` prints the table above from a dump; `find_glyphs.py screens <dir> --dump <dump/all>` lists the discs still visible in 1x captures.

## Triggers in the .2T modes: `triggers_2t` (`EMOTIONALSENSE_TRIGGERS_2T`, `--triggers-2t`)

`stick` (default) | `lr`. In 3.2T, 4.2T and 6.2T songs the lateral notes are the PSP analog stick pushed left or right.

* With `stick`, **only while such a song is being played**, LT = stick X 0 (left), RT = X 255 (right), both = centre; a physical stick outside its dead zone
  wins; LB / RB are L / R always. In menus, 4T and 6T LT / RT are L / R as before. With `lr` LT / RT are L / R everywhere (the 0.1 behaviour).
* The keyboard, always: **Left Shift** = stick left, **Right Shift** = stick right while held, both or none = centre (E / R up to 0.5.0; Q / W stay L / R).
* The game keeps the current style in the options struct (`0x130E58`) at **`0x130E5D`**: 0 4T, 1 6T, 2 3.2T, 3 4.2T, 4 6.2T. Proof: RAM of five songs, one per style (CLASSIC 4T and 6T, EASY 3.2T,
  NORMAL 4.2T, HARD 6.2T), diffed over `0x130000..0x138000`: that byte is 0, 1, 2, 3, 4 (the only byte of the struct that differs this way); polled in the FreeStyle list it goes 0 -> 1 -> 2
  with SELECT (4T -> 6T -> 3.2T) and in the PLAY MODE SELECT routes it is 3 (4.2T) and 4 (6.2T) before the song starts and while it plays.
* The psprecomp layer has no DJMAX knowledge: `psp_ctrl_set_ex(buttons, ax, ay, triggers, stick_moved)` delivers the triggers apart and
  `psp_ctrl_set_trigger_hook(fn)` asks the host "triggers as the stick now?" on every sceCtrl read (`triggers_as_stick_now` in `game/buttons.c`: the option,
  `djmax_playing()` and the style byte in 2..4), in both the SDL and the XInput paths. The two keys are handled in the window layer.
* Tests (`scripts/check_scripts.sh`; test script masks `0x10000` LT, `0x20000` RT, `0x40000` stick left, `0x80000` stick right): in 4.2T with LT / RT hammered and no lane button the
  judge's weight sum (judge `+0x814`) is 206 with `stick` and 6 with `lr` (where the 180 speed steps show LT / RT being L / R); the stick keys reach 106 and 206; in 4T LT is L whatever the option says (15 speed steps).


## Keyboard map (round 53) and controller map (0.5.1)

`launcher.json` keeps one string per action, `key_<action>` (a letter in upper case, a trigger with no key as `""`) and `pad_<action>`; the game's
lists, the PC launcher and RecompLauncher all write these, and the game reads them at start (`es_inputmap_load`, `exit_dialog.c`). `keymap` and
`padmap` hold the last resolved maps (the `keymap` of 0.5.0 and older is the same text), and an entry counts only when it differs from them:
RecompLauncher writes just the action the player changed, and the button it takes has to swap away from the action that held it. `--run` writes the
result back (`es_keymap.sync_file`). `--keymap` / `EMOTIONALSENSE_KEYMAP` replace the file's keys.

**Controller:** the first 12 actions (`up` .. `select`), one button each, by position: `A` `B` `X` `Y` `LB` `RB` `LT` `RT` `LS` `RS` `Back` `Start`
`D-Pad Up/Down/Left/Right` (PlayStation names are accepted). A button another action holds swaps places. A trigger no action holds keeps its role
(`triggers_2t`). The on-screen symbols follow the map for the four face actions; a face action moved to a non-face button keeps its symbol, and the
START / SELECT / L / R pills do not change. The stick is not remapped. The Android launcher has no screen for it (the game's Options has).

One key per action; the default is the one the game always had.

| action | default | action | default |
|---|---|---|---|
| `up` `down` `left` `right` | arrows | `l` / `r` | Q / W |
| `cross` / `circle` | Z / X | `start` / `select` | Enter / Backspace |
| `square` / `triangle` | A / S | `stick_left` / `stick_right` | Left Shift / Right Shift (the .2T side notes) |
| `trigger_left` / `trigger_right` | none (LT / RT: the same as the pad's, used by the `triggers_2t` option) | | |

* **Text:** `cross=z,circle=x`: only what differs from the default (the host starts from the default and applies each pair; a refused pair is
  counted in the log, the rest stands). Names are SDL's key names for the player's layout (`SDL_GetKeyName`: the character, so `z` is wherever the
  player's Z is, even on AZERTY; `Return`, `Left`, `Left Shift`, `Keypad 5`, `PageUp`...). Letters are lower case. `none` unbinds a trigger.
  A comma cannot be a key (it separates the pairs); the rest of the keys are fine.
* **`keymap_v`:** `"2"` in the files 0.5.1 writes. 0.5.0 stored its defaults (`key_stick_left` E, `key_stick_right` R) in every file, so in a file
  without `keymap_v` that has `key_up`, those two values are read as "default", unless `keymap` names the action (`es_inputmap_load`, `from_file`, `LauncherActivity.kt`).
* **Windows:** five Shift presses, or Right Shift held, open the Sticky / Filter Keys prompts; the shortcuts are off while the game has the focus and
  come back when it loses it or closes (`shift_shortcuts`, psprecomp `window.c`).
* **Reserved:** Escape, F9, F11 and F12 are refused; Alt+Enter stays the full screen toggle (with START on Enter, Alt held does not press START).
* **A key another action holds swaps places** with the action being changed (so nothing is left unbound by accident). Only the triggers may have no key.
* **Where to set it:** PC launcher, Options > Controls > Keyboard (a list of the 16 actions; Enter, then the new key; Esc cancels; "Restore default keys");
  the game, SELECT on the title > Keyboard (the same list, applied at once and written to `launcher.json`); the controller list is the row under it, in both; Android launcher, Controls > Keyboard
  (a USB or Bluetooth keyboard; the key codes are named as SDL names them); CLI `EmotionalSense-P3 --keymap cross=z,... | default`.
  `recomplauncher.json` has two `bindings` lists, Keyboard and Controller. A letter it captures is the key's position on a US keyboard, while the
  game reads the letter of the player's layout.
* **The keyboard map does not change the gamepad**, nor does the launcher's own navigation (arrows, Enter, Esc, and Q / E for tabs).
* **How it works (psprecomp `window.c`):** `psp_window_set_key`, `psp_window_set_keymap`, `psp_window_get_keymap`, `psp_window_keymap_reset`; names are
  converted to scancodes when applied. For the game's list, `psp_window_capture(1)` makes the next key press go to `psp_window_capture_key` instead of
  the game or the reserved keys (the key stays hidden from the game until it is let go). `psp_window_keymap_bits` is the pure function the `keymap` ctest checks
  (a remapped press gives the right PSP button, the old key no longer does).
* **Test:** `ctest` (`keymap`), `launcher/tests/test_keymap.py`, `scripts/check_scripts.sh` (`check_keymap`: the list opens by a scripted pad, `EMOTIONALSENSE_TEST_CAPTURE_KEY=k`
  presses K when the host waits for a key, the log shows `keymap` and `launcher.json` `key_up`). The controller list has no scripted route: it was
  checked with a `uinput` virtual pad.
