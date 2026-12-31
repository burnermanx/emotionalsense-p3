# Changelog: EmotionalSense-P3

All notable changes to this project are documented here. The format is
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project
follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

Nothing derived from the game is ever published: no executable, no generated C,
no extracted data, no textures. Releases carry the launcher and the source; you
build the rest from your own disc.

Each version opens with a few plain lines for players (no flags, variables or numbers): they become the
release notes on GitHub. The technical list under `###` headings stays here.

## [Unreleased]

## [0.7.0] - 2026-12-31

- **New: Keysounds with the music.** If you play with an audio offset, the sound of your notes can now stay with the song: each one plays by itself, on time, and the buttons make no sound. It is in the Audio options; the original way stays the default.
- **A new options screen:** choose OPTION on the title and every option of the game and of the recompilation is in one place. SELECT on the title now takes you to OPTION, and tells you once that the options moved there.
- **The options screen has the game's sound and return:** choosing OPTION on the title now plays what the game's own options screen plays, and leaving comes back to the title with its effect.
- **Some items of the original options screen are gone:** data install, save data, reset data and the custom controls.
- **The calibration's test song plays its metronome:** the sound on each bar was silent.
- **Bring your save from a PSP or PPSSPP:** "Disc and save", "Import PSP / PPSSPP save" (on Android: Options, General). Your current save is backed up first.

### Added
- `keysounds` = `buttons` (default) | `music`: `--keysounds`, `EMOTIONALSENSE_KEYSOUNDS`, `launcher.json`, the launchers, the options screen and RecompLauncher (`docs/av-offset.md`).
- Save import (`--import-save PATH --edition K`, the launcher and the Android app). Encrypted saves are decrypted by `pspdecrypt --savedata` (`packaging/pspdecrypt-savedata.patch`) with the key read from the prepared executable.

### Fixed
- The metronome of the calibration's test stage (track 18) made no sound: the game finds a track's sounds by a word of its state, now written for it too (`es_av_player`).
- An encrypted PSP save copied over by hand is set aside as `SD.BIN.psp` instead of being loaded as garbage and overwritten.

### Changed
- The speed slider (music list and pause) shows the number alone, "4.3x", without "AV".
- The host's options screen covers the game's OPTION screen, which runs underneath, unseen, for its music and its return to the title (`ES_TITLE_SUB_OPTION`, all six editions; `docs/options-dialog.md`).
- The host's options screen replaces the game's OPTION screen (START or confirm on the title item); the SELECT menu is removed; SELECT on the title now turns the carousel to OPTION, with a note shown once, and the title keeps the "Press SELECT for options" hint. Gear position, difficulty, sound output and auto save are written to `SD.BIN` byte by byte, only when the file is the one read at opening (`docs/options-dialog.md`).

## [0.6.0] - 2026-12-26

- **Smoother buttons in the launcher:** the circles, arrows and rounded boxes no longer have jagged edges.
- **No level up prize screen with everything unlocked.** With nothing left to win, the game kept handing out "Player Male" after a song; the level up dialog no longer opens (the level still goes up and is saved). With the item unlock off it appears as before.
- **The song's title card stays for 2 seconds** before the gameplay, however fast the song loads.
- **"Keyboard" is now a choice of button symbols**, and on Android the on-screen buttons show the keys (Enter, Esc, Ctrl, Tab) when you play with a keyboard.
- **The keyboard no longer locks you out of the menus.** Menus always use the arrows, Enter, Esc, Shift, Tab, Ctrl and Backspace, shown on screen; the keys you set are only for the songs, and the number pad can be set too. Because of this, keyboard keys changed before this version go back to the default once (also those set in RecompLauncher).
- **High frame rate now works on Windows.** The game keeps its full speed on fast screens, and "Automatic" turns it on by itself again when your graphics driver allows it.
- **Exact note position, always.** Each note is drawn exactly where the song has it, so long notes and speed changes no longer shake, and short notes and bar lines come in from the very top of the lane. It works whenever the high frame rate is on.
- **Variable refresh (VRR) screens get the smoother notes too**, without changing any option.
- **Changing the speed no longer drops frames**, and the "AV" number shows in the song list again with high frame rate on.
- **Smoother notes on 60 Hz screens and phones too.** High frame rate now also works there: each picture shows the notes where they are at that moment.
- **The turntable is now on the Shift keys.** On the keyboard, hold Left Shift for the left lane and Right Shift for the right lane; let go to return to the middle. You can change both in the Keyboard list.
- **Android: choose where the on-screen buttons sit.** Options, Controls, "Button position" sets their height and how far they are from the sides of the screen, always the same on both. The buttons move as you drag the sliders.
- **Sharper background videos.** The videos are now upscaled with AMD FSR 1.0 and sharpening instead of just stretched
  (Vulkan, internal resolution 2x or more). "Video upscaling" in the options turns it off.
- **Updating turns the smoother notes on.** If High frame rate or Exact note position was off, the first run of
  this version sets it back to the default. You can turn it off again in the options; it then stays off.
- **The calibration shows your keys and buttons as pictures.**

### Added

- Exact note position (`game/lane.c`): high fps places notes, long notes and bar lines from the song's clock, not by matching frames. All six editions. Not an option; `--exact-notes off` / `EMOTIONALSENSE_EXACT_NOTES=off` for diagnosis.
- Android: `touch_height` (0 to 25 %) and `touch_side` (-8 to 16 %, both sides alike), with a live preview (`TouchPositionActivity`).

### Changed

- Keyboard: `stick_left` / `stick_right` default to Left Shift / Right Shift (were E / R). The E / R that 0.5.0 stored as defaults follow; `keymap_v` marks the new files.
- Windows: the Sticky, Toggle and Filter Keys shortcuts are off while the game has the focus.
- Windows: high fps presents a frame only when the screen has shown the one before (`EMOTIONALSENSE_PRESENT_AHEAD`), and `auto` is on again when the driver has `present_wait`.
- High fps also runs on a fixed 60 Hz screen, on PC and Android (`psp_render_high_fps_60`), and `auto` turns it on there.

### Fixed

- `sceKernelGetThreadExitStatus` returns the thread's status, as on the PSP or that it is still running (it returned 0), so the Lounge's video list and image gallery wait for a picture still loading.

## [0.5.0] - 2026-12-23

- **New: you can now change the controller buttons**, in the game (Options, "Controller") and in the launcher ("Controller"). The button symbols on screen follow your choice.
- **RecompLauncher: keyboard keys and controller buttons can be changed there** (it could only restore the default keys).
- **Windows: changing the keyboard keys now works.** The game refused every change and kept the default keys.
- **Windows: quitting now closes the game.** It stayed stuck in the background after you quit, and crash reports could get stuck the same way.
- **Windows: high frame rate no longer turns on by itself.** On some screens it slowed the game down. You can still turn it on in the options.
- **Music now starts where a PSP starts it**, up to about a tenth of a second earlier than before.
- **New: guided audio and video calibration.** "Calibrate audio and video" (Audio tab, in the game, in the launcher and on Android) has you tap to a sound, then to the notes, try the result, fine-tune it and save. You can also do only one of the two, and after preparing a game you are asked once whether to calibrate. The audio offset now goes up to 500 ms.
- **New icon** on Windows, Linux and Android.
- **Android: a new launcher and new touch controls.** The launcher was redrawn, and the on-screen controls now follow the key mode of the song. The classic pad is still there in the options.
- **Android: the OK button on the result screen no longer covers your score.**
- **Android: if installing the game module fails, the launcher now says why** (no free space, for example).
- **Linux: the game now starts on a clean Fedora** and other systems without the screen saver library.
- **The options menu no longer slows the picture down.** Moving through it made the game behind it stutter, most of all on a Steam Deck.
- **Android: the progress bar follows the work again.** Preparing a game a second time showed 100% from the start, and installing the module kept showing the last 100%.
- **New: audio and video offsets.** If the sound reaches you late, raise the audio offset and the notes wait for it; if your screen shows the picture late, raise the video offset and the notes are drawn earlier. Both are in the options menu (Audio tab), in the launcher and on Android, start at zero and also apply in Mission mode. The music itself never moves.
- **"Restart the game" no longer closes the window (Linux).** The menu's restart reloads the game in the same window, and the options you changed before it are the ones the new run uses. Closing the menu after changing an option that needs a restart now asks "Restart to apply the changes?": RESTART restarts at once, CANCEL (the default) puts the old values back.
- **The launcher window is now titled just "EmotionalSense-P3"**, in every language.
- **The save folder is now `ULKS46236`** (the game id, as on a PSP and in PPSSPP, the same on every system). The old `ULKS46236<>` folder is imported by itself, once.

- **The texture upgrade box no longer stays on screen.** It fades in when the work starts, stays three seconds and fades out; the same when the new textures are ready.
- **Android: new textures are upscaled by default.** When you come back from the game, the textures it found are upscaled in the background (with the AI pack built), never while the game runs. You can still turn it off in Textures; if you changed it before, your choice stays.
- **Notes and keys panned to one side no longer fade away on a single speaker.** The game pans some sounds by flipping one side, which cancels itself when both sides are mixed.
- **New: audio output, stereo or mono.** On a device with a single speaker choose Mono, so that nothing on the other channel is lost. It also applies to headphones.
- **Android: audio latency now starts at "Auto"**, which makes the sound reach you sooner. If you hear crackles, raise it in the Audio tab. A value you had chosen is kept.
- **New: audio buffer option (PC), and "Auto" in the Android audio latency.** On Android the audio options now have their own tab.

### Added

- Guided calibration in a real stage (`docs/calibration.md`): `--calibrate`, `EMOTIONALSENSE_CALIBRATE`, `ES_CALIB_AUTOTAP` (test aid). `audio_offset` range is now -200..500. Menu, fine adjustment on the result, finish early (START), a one-time offer after a preparation (`calib_prompted`); it also opens with no save yet. 
- ATRAC3+ streams start where the music starts, as on a PSP (`game/atrac_skip.h`, `ctest` `atrac_skip`): `sceAtracDecodeData` drops the encoder delay (65 to 96 ms, per file, from the `fact` chunk) and returns a short first block; `GetNextSample`, `GetNextDecodePosition` and `ResetPlayPosition` follow. Before, the port played it as part of the music. See `docs/calibration.md`.

- psprecomp `75353f8` (15 commits), and `psp_audio_mono` (the final mix as (L+R)/2, off by default).
- `__sceSasSetVolume`: a negative volume keeps its magnitude (no phase inversion), registered by NID over the toolkit's handler.
- `--audio-output stereo|mono` / `EMOTIONALSENSE_AUDIO_OUTPUT` / `audio_output`; `--audio-buf auto|low|normal|high|ms` / `audio_buf` (the toolkit's `EMOTIONALSENSE_AUDIO_BUF_MS`); in-game menu and PC launcher get an Audio tab (the offsets moved there).
- Licences of the Android libraries (`licenses/AndroidX-apksig-LICENSE.txt`).
- Android: Jetpack Compose launcher and adaptive touch overlay (`docs/android-touch.md`); the result screen uses one confirm button placed from the picture's rectangle; the release workflow generates the launcher assets before the APK.
- `--audio-offset` (-200..300 ms) and `--video-offset` (-200..200 ms), `EMOTIONALSENSE_AUDIO_OFFSET`/`_VIDEO_OFFSET`, `audio_offset`/`video_offset` in `launcher.json`, sliders in `recomplauncher.json`, a numeric row type in the in-game menu; all six editions (`game/av_offset.c`, `docs/av-offset.md`).

### Changed

- `launcher.json` keeps one entry per action (`key_*`, `pad_*`) besides the resolved `keymap` / `padmap` texts.
- Linux: the game is built as a library (`libEmotionalSense-P3-game.so`) and `EmotionalSense-P3-game` is a small shell (`shell/main.c`) that makes the window and loads it; the exit code 76 reloads the library in the same process (`docs/shell.md`). The kit compiles the game once (library, `-fPIC`; the shell is one more small file): preparation compile time unchanged (zig, 16 jobs, cold cache: 24.0 and 24.2 s before, 24.4 and 24.3 s after). `ES_SHELL_LIB` (CMake, ON on Linux), `target.json` `game_lib`, `manifest.json` `shell_source`; Windows and Android unchanged.
- `game/host.c`: `es_game_run` (library) or `main`; on a restart `restart_options` reads the options the menu can change from `launcher.json` over the command line and the environment. `crash.c` `es_crash_shutdown`, `hle_djmax.c` `es_hle_shutdown`. psprecomp: an adopted window gets the host's start mode, title and icon; the present thread frees its scratch copies when the window ends.
- `scripts/check_scripts.sh`: `check_shell_restart` (same pid, 76/76/0, library unmapped, the saved option applied), `check_restart` runs with `ES_SHELL_RESTART=0`. `release_guard` knows the library's name.
- the upscaler's corner box (`game/exit_dialog.c` `toast_alpha`) fades in over 0.25 s, holds 3 s and fades out over 0.5 s, once when a batch starts (again after a match) and once per "done" sequence; before, "Upgrading new textures" stayed until the batch ended or a match started. Each fade step is a new overlay generation; the hold is one, so it still costs nothing while it stands still.
- Android: `texpack_auto` is on by default again (`TEXPACK_AUTO_DEFAULT` in `LauncherActivity.kt`; the in-game dialog drops its Android-only default, so its first value and "Restore defaults" follow `CONFIG_DEFAULTS`, on). The work still runs only after the game closes, in the foreground service.

## [0.4.1] - 2026-12-09

- **Every launcher option is now in the game menu too.** The menu you open with SELECT on the title has all the tabs and options of the launcher's Options: full screen rate, the AI textures (on or off, quality, upscale new textures, texture upscale), key sound trim, unlock all songs and items, language (the menu changes language at once), update check and "Restore defaults". The AI texture pack itself is still built in the launcher.
- **The options menu in the game is as smooth as the game.** Opening it with SELECT no longer makes the picture crawl on a screen above 60 Hz, such as the Steam Deck's: it now runs as smoothly as the rest of the game.
- **New textures are upgraded only between songs.** The AI upscaling of newly found textures no longer runs while you play a song; it works in the menus and the song list, stops at once when a song starts and picks up again afterwards. A small box in the bottom right corner tells you when it is working and when the new textures are ready.
- **AppImage managers show the version.** Gear Lever and similar apps now show which version of the AppImage you have.

### Fixed

- the in-game options dialog (and the exit and restart boxes, the title's version and hint) was drawn on the CPU on every presented frame, twice in the Vulkan direct present (over black and over white, for colour and coverage). With the dialog open, a 90 Hz screen showed 20 frames a second at 3x (49 ms in the overlay per frame; the game itself kept 60 vblanks a second); at 60 Hz (the SDL path) the overlay took 13.5 ms of every 16.7. Now the host tells the window when the overlay changes (`psp_window_set_overlay_gen`, psprecomp): with the same generation the Vulkan direct present keeps the layer already on the GPU and does not call the overlay (0.5 us a frame), and the SDL path keeps the layer it built once and only blends its box over each frame (1 ms at 3x, 1.6 ms at 4x). Measured on a headless gamescope at 60 and 90 Hz, scales 1, 3 and 4: presented frames a second with the dialog open equal those with it closed (90 against 90). Navigation is immediate (a key press changes the generation, the next presented frame draws it).
- the background texture upscaler ran during a song too, on the GPU the game uses. It now runs only outside a match.
- the AppImage's desktop entry has `X-AppImage-Version` (`scripts/build_launcher.py`), so AppImage managers such as Gear Lever show the version.

### Added

- the in-game options dialog has every option of `OPTION_TABS`: `refresh`, `texpack`, `texpack_model`, `texpack_auto`, `tex_upscale`, `key_trim`, `unlock`, `unlock_items`, `language`, `app_update_check` and the action `restore` (`es_opt_def.kind`: value, JSON boolean, language, pack, action; `scripts/gen_opt_text.py`). `unlock` and `unlock_items` are written to `launcher.json` as booleans (`es_json_set_raw`; `es_json_get` returns true/false/numbers as text). `language` changes the dialog's own texts at once (a per-language text cache; "auto" is the system's language, as at start). `texpack` turns on only with a built pack (`<root>/textures/.es-complete`; otherwise "Not built" and a one-line note), `texpack_model` carries a note that the pack is rebuilt in the launcher; nothing is built or downloaded in the game. "Restore defaults" opens the Restart box's yes/no with its own question and writes the launcher's defaults (`CONFIG_DEFAULTS`; Android's `texpack_auto` is off) for every option the build shows, plus the keyboard map; language is kept, as in the launcher.
- `launcher/tests/test_options_parity.py`: fails when an `OPTION_TABS` key has no row in `es_opt_defs` (tab and place included), when the game has a row the launcher lacks, or when a first value is not the launcher's default. The only exception is `keymap` (the Keyboard row).
- route `check_options_parity` in `scripts/check_scripts.sh`: changes each new option in the game, reads `launcher.json` back with `es_main.load_config`, then runs "Restore defaults" and compares with `CONFIG_DEFAULTS`.
- `psp_window_set_overlay_gen(fn)` / `psp_window_overlay_gen()` (`psprecomp/include/psprecomp/window.h`): an overlay says when its picture changes; 0 means "unknown, draw every frame" (the host returns 0 while the speed label fades or the speed UI patches the frame). `game/exit_dialog.c` `es_exit_overlay_gen` is a hash of every variable the drawing reads, so no state change can be forgotten (`game/host.c` `es_overlay_gen`). `EMOTIONALSENSE_OVERLAY_GEN=0` turns it off, for comparison.
- the performance log has `ov_calls/s`, `ov_reuse/s`, `ov_us/call` and `ov_ms/s`: the time the present thread spent on the overlay, in both paths. `EMOTIONALSENSE_OVERLAY_SHOT` with the SDL layer path logs `overlay check: layer vs direct` (the layer is within 1 level of the overlay drawn directly on the same frame, 2 on a rare pixel).
- the game publishes the scene to the launcher: `<EMOTIONALSENSE_TEX_QUEUE>/.scene` (`play` in a match, `out` elsewhere), written only on a change (temp file and rename). The launcher's `AutoUpscaler` reads it every second: no batch in a match; a match that starts in the middle of a batch kills the upscaler process (a watcher thread at 0.1 s, `make_tex_pack.NCNN_SPAWNED` / `build_pack(on_spawn=)`), the files stay queued and nothing partial reaches the pack; it resumes the moment the match is over (not after the 30 s). No `.scene` (an older game): as before. `es_main.spawn_game` deletes both state files before it starts the game.
- the launcher writes its progress to `texqueue/.status` (`run <left> <seq>`, `done <made> <seq>`, `idle 0 <seq>`, atomic); the game reads it at most once a second, never in a match, and draws a small box in the bottom right corner ("Upgrading new textures (N)", "New textures ready (N)" for about 3 seconds) in the five languages (`scripts/gen_opt_text.py`: `toast_run`, `toast_done`). It never covers a dialog, takes no input and has its own overlay generation, so it costs nothing while it stands still.
- routes `scripts/options_idle.script` (the options dialog left open, for the measurement) and `scripts/options_shots.script` / `options_shots_cross.script` (title hint, options tabs and values, exit and restart boxes).
- tests: `AutoUpscaler` in a match, interrupted by one, resumed after it, without a scene file, with a stale one at spawn.

### Changed

- Android: `applyGameOptionChanges` also takes `tex_upscale`, `app_update_check`, the booleans `unlock` and `unlock_items` and `texpack_auto` ("on"/"off" in `launcher.json`) from the game's dialog; the rows the app has no setting for (full screen rate, key trim, language, the AI pack and its quality) are not shown there.
- the label column of the dialog may be 240 units wide (was 205) for the longest launcher labels (Spanish "key sound latency trim").
- the hint of "Upscale new textures" (five languages and `recomplauncher.json`) says the work happens in the menus and the song list, never during a song. Android is unchanged (it processes the queue after the game closes, off by default).
- `AutoUpscaler`: a batch note per start and end with the time (`HH:MM:SS auto upscale: ...`) in the launcher's stderr.

## [0.4.0] - 2026-12-08

- **Every version of the game.** Besides the Korean disc, the Japan and USA discs, the USA PSN version and the Korean 1.02 and USA 1.01 updates now prepare and run, on PC and on Android. Pick the one to play in the launcher; an update takes the save of its disc the first time.
- **Options right in the game.** Press SELECT on the title screen to change the options without leaving, and "Restart the game" applies the ones that need a restart.
- **Your own keyboard keys** for every button, in the launcher and in the game.
- **The program updates itself.** It tells you when a new version is out and installs it with one click; saves and settings are never touched. You can turn the check off.
- **AI textures for every version**, and textures the pack still lacks are upscaled in the background while you play (on PC; on Android it is an option you can turn on).
- **New touch controls on Android.** A large touch keyboard with only the keys of the play mode (tap between two keys to press both, slide for the stick in the .2T modes), a pause button at the top, and an optional gesture mode for the menus. The on-screen pad stays one tap away.
- **The Android app speaks English, Spanish, Japanese, Korean and Portuguese**, following the language of the phone.
- **Fixed:** the game no longer crashes after a few minutes on the title screen.
- **Fixed:** the opening video of the American versions no longer stutters, and making the AI texture pack no longer stalls on a song.

### Added

- Android: the app now speaks English, Spanish, Japanese and Korean (and Portuguese), following the language of the device: the launcher, the options and their hints, the dialogs, the notifications and the touch controls. Any other language shows English.
- every visible text of the Android app moved to `res/values/strings.xml` (English, the default) with `values-pt`, `values-es`, `values-ja` and `values-ko` (`values-pt` also serves Portugal); `Txt.kt` gives the code that has no Activity (jobs, notifications, tables) the strings and `"... (default)"`; `Keymap.LABELS` reads the stick and trigger names from them. The phrases are the ones of `launcher/locales/*.json` where the option is the same. `launcher/tests/test_android_strings.py` fails if a language lacks a key or a visible literal is left in a `.kt` (mark a deliberate one `// i18n-ok`). Docs: `docs/android-i18n.md`.
- Android: new touch control. In a song the screen now has a touch keyboard: only the keys of the play mode, large, beside the lanes; a tap between two keys presses both; in the .2T modes a slide along the left side moves the stick; a START button sits at the top. The menus keep the PAD. The switch at the top (and "Touch control" in the launcher) goes between PAD (everything as before), the new default PAD in the menus with the touch keyboard in the song, and GESTURES: swipe for the direction keys, tap to confirm, an arrow to go back, touch areas in the song list, and taps on the host's own dialogs (exit, options).
- `GameActivity.nativeGetTouchContext()` and `nativeHostDialogTap()` (`game/host.c`, `#ifdef __ANDROID__`) give the overlay the scene, key mode, playing, paused, confirm-with-cross and host-dialog state in one `Int` (read every 50 ms, `overlay: ctx ...`) and let a tap reach the exit and options dialogs (`game/exit_dialog.c`, Android only). `TouchTable.kt` holds the screen areas, the keys of each mode and `TouchStyle` (`touch_style.txt`, shared with the launcher option "Touch control", default PAD in the menus and touch keyboard in the song); see `docs/android-touch.md`. Android only: no PC launcher, `launcher.json` or `recomplauncher.json` change (explicit exception to the new-option rule).
- "Restart the game" in the game's options, right above "Open the launcher": the options that only apply at the next start can now be applied without going through the launcher. It asks to confirm and then closes and opens the game again.
- exit code 76 (`ES_EXIT_RESTART` / `es_main.GAME_EXIT_RESTART`, `after_game` = `"restart"`): the Tk launcher runs the same command again with its window hidden; Android `GameActivity.restartFromGame()`. New launcher locale keys `options.restart*` (5 languages), strings generated by `scripts/gen_opt_text.py`; route `check_restart`. Not a launcher option, so not in `recomplauncher.json`. `docs/options-dialog.md`.
- with the AI texture pack on, textures the game finds that the pack does not have yet are now upscaled in the background while you play, and they appear in the same session (never in the middle of a song). It is on by default and has an option (Textures tab); on Android the new textures are upscaled when you come back from the game.
- the game rescans the pack on a scene change that is not a song when `<pack>/.added` changes (size or mtime) and loads only the new names (`tex pack: +N new files`) through the same workers and memory budget: the first scan's `g_pj[]` stays sorted and untouched (lock-free binary search in `pack_want`), new names go to a second list `g_pa[]` that only the render thread appends to (release store of the count) and workers read under `g_pack_m`. A texture already on the GPU with the original art switches the next time it is looked up (the cache entry made from the original is no longer a hit), which is the next frame that uses it outside a song, and the next scene inside one. `launcher/es_texpack.py` `AutoUpscaler` (a thread started by `es_main.spawn_game(..., cfg=)` for the window and `--run`, stopped by `finish_game`) looks at `texqueue/` every 30 s (the first look 30 s after the game starts), takes the files the game finished writing (3 s old), upscales 8 at a time into `<data>/texstage` (ncnn `-j 1:1:1`, `-t 128`, nice 19 / BELOW_NORMAL, 1 thread), compresses there, renames into the pack and bumps `.added`; the pack marker is never removed. Only for a pack made with `avideo4` and tools already on disk (nothing is downloaded during a game). Option `texpack_auto` (`on` default; `--texpack-auto`, `EMOTIONALSENSE_TEXPACK_AUTO`, Textures tab, `recomplauncher.json`). `EMOTIONALSENSE_TEX_TRACE=1` also logs the first pack answer per key. Android: `autoUpscaleQueue()` in `LauncherActivity.onResume` after `launchGame()`, same job and service as "Build pack", checkbox `texpack_auto`.
- the play screen has "Prepare another disc..." (for example the USA or Korean disc after the Japanese one), and the game's options (SELECT on the title) are split into the same tabs as the launcher, switched with L and R.
- you can choose the keyboard keys for each button (USB or Bluetooth keyboard too), in the launcher (Options, Controls, Keyboard) and in the game (SELECT on the title, Keyboard); there is a "restore default keys" and the triggers can have keys too.
- the program tells you when a new version is out and updates itself with one click (you can turn the check off in the options); your saves and settings are never touched. On Android the app now has internet access, used only for this.
- you can pick which version of the game to play (Korea, Japan, USA, PSN and the Korean 1.02 and USA 1.01 updates) in the launcher, and prepare an update from its folder there; the save of the base version is copied over the first time.
- the AI texture pack now works with whichever version of the game you have (Korea, Japan, USA, PSN or the updates): it is made from your own disc, one pack is shared by all versions you prepare, and what another version draws that the pack lacks is added later like any new texture.
- Keyboard map (round 53, `docs/buttons.md`): psprecomp `psp_window_set_key` / `set_keymap` / `get_keymap` / `keymap_reset` / `capture` / `capture_key` / `keymap_bits` (the key table of `window.c` is now data; scancodes from SDL key names; Escape, F9, F11 and F12 refused; a taken key swaps; triggers bindable), host `EMOTIONALSENSE_KEYMAP` / `--keymap`, `launcher.json` `keymap` (a string), `launcher/es_keymap.py` (Tk keysym to SDL name, swap, reserved), PC launcher screen and `--keymap` CLI, in-game "Keyboard" list (glyph atlas for key names in `gen_opt_text.py`, 5 languages; the 16 action names are `keymap.action.*` in `launcher/locales/*.json`, shared by the game, the PC launcher and `Keymap.kt`: the d-pad and the four faces are the PSP symbols (↑ ↓ ← → × ○ □ △) in every language, drawn as shapes in the PC launcher, whose Latin face lacks them; a capture that ends with a button still down ignores the pad until it is released), Android `Keymap.kt` and "Keyboard…" dialog, `recomplauncher.json` `keymap` (restores the default only), ctest `keymap`, `launcher/tests/test_keymap.py`, `check_scripts.sh` `check_keymap`.
- `game/opt_json.c` keeps a nested value (`app_update_info`) instead of treating the file as unreadable, escapes `"` and `\` when it writes, and takes values up to 1 KB.

- Program update checker (round 52, `docs/app-update.md`):
  - `launcher/es_appupdate.py`: the latest final release (never a `-rc`) from the GitHub API at most once a day, in a thread, errors only logged; version compare, player notes (the top of the release body), the package of the platform and its sha256 from the release's `SHA256SUMS`; cached in `launcher.json`.
  - One-click apply: AppImage (new file beside the old, the old deleted by the new at its first start), `.zip` / `.tar.gz` (file-by-file swap through `*.old`, all undone on any failure, `EmotionalSense-P3-data/` never touched), Android (`AppUpdate.kt`: download, sha256, `PackageInstaller` session; a different signature gets a clear message, nothing uninstalled; new `INTERNET` permission). Under RecompLauncher only the notice.
  - Option `app_update_check` (`on`/`off`): `launcher.json`, `--app-update-check`, `EMOTIONALSENSE_APP_UPDATE_CHECK`, Options > General in 5 languages, Android row, `recomplauncher.json`; `--check-update`. `startup_action` opens the launcher once per known version. `release.yml` verifies `SHA256SUMS` with `sha256sum -c`.
  - Tests with a fake release served by `http.server` (`EMOTIONALSENSE_APP_UPDATE_URL`): AppImage, tar.gz, zip, failure half way undone, data folder md5 intact, wrong sha256, unsafe archive path.
- AI texture pack for every edition (round 51d):
  - The dump runs the routes of `scripts/dump/` with the game of the edition the player has (the one on screen or last played; `--build-textures --edition <key>`; Android: the one selected). The scratch folder is laid out like the player's (`--data <scratch> --edition <key>`, an update edition with its base's disc linked where the host looks for it, its `PBOOT.PBP` and `DATA.TPA` carried in `ms`), a route may have a `<route>_<edition>.script` variant (none was needed: every route reaches the same scenes in the six editions, the circle press works in the US editions through the confirm swap), and the `.poke` files' scene machine pointer is swapped per edition (`es_texpack.APP_PTR`, `Edition.APP_PTR`, tests compare both with `game/editions/*.h`).
  - One pack for every edition: `<data>/textures`, `<data>/texqueue` and the pack's tools stay in the data root; the game of any edition is handed them with `EMOTIONALSENSE_TEX_PACK` / `EMOTIONALSENSE_TEX_QUEUE` (Android too). The dump of a non-KR edition is `textures-dump-<edition>/` (`release_guard` refuses it). A pack made before this round (KR 1.00) is valid as is.
  - Button-rule textures stay PNG in every edition: the converter keeps the union of every edition's `glyph_keys.txt` (new `EMOTIONALSENSE_KEEP_PNG=<file>` for `--compress-textures`; the game still adds its own).
  - A data folder with only one non-KR edition prepared now opens that edition when none was played yet. `ES_DUMP_SCENELOG=1` writes each route's scene log (how the routes are proved).
- Android with every edition and the RecompLauncher marker (round 51c, V4c):
  - The Android app prepares and runs all six editions (Korea 1.00 and 1.02, Japan, USA 1.00 and 1.01, USA PSN 2.00): the disc image says which one it is (`Edition.kt`, a port of `es_edition.py`: same SFO triples and sha256 of the decrypted module, checked against the Python table by `launcher/tests/test_android_edition.py`), `disc_lba.txt` is written for the non-KR discs, and each edition has its folder as on the PC (`filesDir` for kr100, `filesDir/editions/<key>` for the rest).
  - Updates (kr102, us101): "Update: choose the PBOOT.PBP folder..." takes a folder through the Storage Access Framework (the one that holds `PSP/GAME/<ID>/PBOOT.PBP` and `DATA.TPA`), needs the base disc prepared, keeps only its two files (the edition points at the base's disc, `ES_DISC_EDITION`), and copies the base's save and records once, with a backup in `save-backups/`.
  - The kit carries the host objects of every edition (`scripts/android_build_deps.sh`, default all six, `--edition <key>` for one; manifest format 3, `editions.<key>.{wrap,host_objs}`): the sources that read the edition table (found by the compiler's dependency list) are built once per edition, the other 9 once.
  - One module package carries the library of every prepared edition (`libemotionalsense_game.so` for kr100, `libemotionalsense_game_<key>.so` for the others) so installing one never drops another; the picker ("Edition", with two or more prepared) remembers the last edition and opening the app starts it; `GameActivity` loads that library and passes `--edition`.
  - RecompLauncher: `--prepare` writes `<data>/es_prepared.json` (the editions prepared) for any edition, and `done` in `recomplauncher.json` is that file (`prepared.json` stays KR 1.00's alone). The USA PSN dump left `dumps`: its CRC is the player's own and the schema has no entry without one.

- Updates as editions (round 51, v0.4 step V4a): the Korean update 1.02 (`kr102`) and the US update 1.01 (`us101`) run with the update's own code and data.
  - `game/editions/kr102.h` and `us101.h` (addresses only), written by `scripts/edition_study/s13_table.py` (generalises `s13_jp.py`) from `us200.h` through the signature match: 49 of 58 addresses unique, 2 by callees, 5 similar (3 of them with the call context confirmed), 1 by link order (by hand: `ES_FN_SOUND_START_B`); `docs/editions.md` section 14.
  - `es_main.py --update <folder or PBOOT.PBP>` prepares an update: the `PARAM.SFO` of the `PBOOT.PBP` says which one it is (unknown, the patcher `.exe` and a base edition that is not prepared are refused, in five languages), `pspdecrypt` (with `packaging/pspdecrypt-pboot-seed.patch`, as a separate process) decrypts its `DATA.PSP`, the sha256 of the module is checked, the C is generated and compiled into `<data>/editions/<key>/`. The update's `PBOOT.PBP` and `DATA.TPA` go to `<edition>/ms/PSP/GAME/<DISC_ID>/`, as on a PSP.
  - The update has no copy of the disc: `ES_DISC_EDITION` in its table names the base edition (`kr102` on `kr100`'s disc, `us101` on `us100`'s) and `psprecomp` gets `psp_io_set_disc_root` (`disc0:` and `disc_lba.txt` of another folder). Works the same on Windows and Android (no links).
  - The update's executable opens `ms0:/PSP/GAME/<DISC_ID>/DATA.TPA` by itself and combines it with the disc's: measured with `PSPRECOMP_TRACE_IO=1`, no overlay, no working directory, no `argv[0]` needed.
  - The first preparation copies the base edition's save and `es_scores.json` to the update (a backup of the base's in `save-backups/`; never over a save the update has). `--edition kr102|us101 --remove-update` removes the game, the code and the update's files and keeps the saves.
  - The app remembers the edition played last (`edition` in `launcher.json`) and opens it; if it is gone, KR 1.00 as before. One note, said once, for whoever had the old `<data>/update/` folder (not deleted).
  - `scripts/check_scripts.sh` with `ES_CHECK_EDITION=kr102|us101`; tests in `test_update.py` (PBOOT lookup, edition by SFO, base missing, the other edition's PBOOT, bad `DATA.TPA`, save copy, removal, last edition, the notice).

- Edition picker and update preparation in the PC window (round 51b, V4b): the play screen gets "Edition: <name>" (left/right or OK cycles the prepared ones; it shows only when there is more than one) and "Prepare an update..." (when `kr100` or `us100` is prepared); the setup screen's update row works now. The window prepares the edition of the chosen disc (Korea, Japan, USA, PSN), not only KR 1.00.
  - Choosing an update: the folder that holds `PBOOT.PBP`, or the file; refused with a clear sentence when its base is not prepared. After it, the new edition is the current one and the base's save and records are copied over once, with a backup (the window says so; no question asked).
  - The save path, the save backup and "open the save folder" follow the selected edition (`ULKS46236`, `ULJM05836` or `ULUS10538`).
  - The old `<data>/update/` note is shown once on the launcher (and then the game does not open by itself that time); the folder stays.
  - `--prepare --iso <image>` now tells the edition from the image's `PARAM.SFO` when `--edition` is not given (`es_prepare.disc_edition`), so one input in `recomplauncher.json` serves every disc.
  - `recomplauncher.json`: a `dumps` entry per disc (Korea, Japan, USA, USA PSN decrypted; size and CRC32 measured on the files), and the setting "Edition to play" (`edition` in `launcher.json`). There was no `update` option to remove; the updates stay a launcher/CLI step (the schema has no optional input that I could confirm).
  - Locales in the five languages (`edition.*`, `main.edition`, `main.update`); tests in `test_update.py` (`PickerLogic`) and `test_recomplauncher.py`.
  - Android: not done in this step (see `docs/editions.md` section 15).

- Version and options on the title (round 50): the version (`0.4`) at the top left of the title with the hint "Press [SELECT] for options" under it (the symbol follows the button style), and SELECT opens an options dialog (`docs/options-dialog.md`).
  - `game/exit_dialog.c`, `game/opt_json.c`, `scripts/gen_opt_text.py` (texts from the launcher locales): 15 options, button symbols apply at once, the others say they need a restart; every change is written to `launcher.json` (atomic, other keys kept); the PC launcher rereads it when the game ends; Android applies it in `onResume`.
  - Opening the app starts a ready game at once (PC Tk launcher; Android already did); the dialog's last row "Open the launcher" leaves with exit code 75 and shows the launcher; a normal exit closes everything, an error or crash keeps the launcher with the message.
  - `scripts/check_scripts.sh`: `check_options` and `check_launcher_back`; tests `test_opt_json.py` (C writer) and the launcher decisions in `test_options.py`.
- Japan disc (round 49, v0.4 step V3): the Japan disc 1.01 (`jp`, ULJM05836) prepares, builds, runs and repaints its menus with the Xbox, Steam Deck and Switch looks.
  - `game/editions/jp.h` (addresses only) is written by `scripts/edition_study/s13_jp.py` from `us200.h` through the signature match with the PSN build as the reference (same code lineage as JP): every wrap and return address is a unique, by-callee or call-context-checked match (against KR the same table left 13 approximate and 7 for review); the data addresses move by +0x1C08 from KR. By hand: the sound-start stub and the anti-copy format-string range. `es_edition.py` lists `jp` as supported; confirm button: circle, like KR; save `ULJM05836<>`.
  - `game/editions/jp_glyphs.inc` (26 disc rows, 7 pill boxes), from a texture dump of the JP disc; the pills read L / R as in the PSN build; the JP title has no Yes / No atlas.
  - `scripts/check_scripts.sh` with `ES_CHECK_EDITION=jp`: every KR route runs unchanged (no `*_jp.script`), including the button-style capture check.
- Button symbols in every supported edition (round 48b): the Xbox, Steam Deck and Switch looks (and the pill words of SELECT, START, L, R) now repaint the menus of the US disc 1.00 and the US PSN 2.00 as they do the KR's. The glyph rules moved out of `game/hle_djmax.c` into one list per edition (`game/editions/<key>_glyphs.inc`, named by `ES_GLYPH_RULES_INC` in the edition table; numbers only: texture key, size, rectangle, symbol). `kr100_glyphs.inc` is the old table unchanged. The US editions share `us_discs_glyphs.inc` (KR's layouts under other keys, circle and cross traded) and add their pills; in the PSN build the speed pill is another texture that reads L / R. `scripts/find_glyphs.py catalog` takes `--templates <dir>` (a dump of another edition may lack the texture the templates are cut from). The button-style capture check of `scripts/check_scripts.sh`, skipped outside KR, runs in `us100` and `us200`. Measured on 1x captures: the original discs and pill words show up in the PlayStation style (hundreds of hits), 0 in Xbox, Steam Deck and Switch, in both editions.
- Edition infrastructure (round 47, v0.4 step V1; the KR 1.00 behaves as before, same generated C, same captures, same `es_scores.json`):
  - `game/editions/<key>.h` holds every guest address and struct offset the host uses (18 wrapped functions, globals, return addresses, offsets, the poke paths); only `kr100.h` is filled, the other keys (`kr102`, `jp`, `us100`, `us101`, `us200`) exist empty and the build refuses them. `game/CMakeLists.txt` takes `-DES_EDITION=<key>` (default `kr100`) and makes the `--wrap` list from the `ES_FN_` lines of that table; `game/edition.h` pastes them into `__wrap_`/`__real_` names. The host takes `--edition <key>` and refuses a key other than the one it was built for.
  - `launcher/es_edition.py`: the edition from the `PARAM.SFO` (`DISC_ID`, `DISC_VERSION`, `APP_VER`) and the sha256 of the decrypted module; unknown or not yet supported editions are refused with a message in the five languages (`err.edition_unknown`, `err.edition_unsupported`, `err.edition_exe`). `--edition <key>` in the launcher CLI; `kr100` is the data folder itself, the others use `<data>/editions/<key>/` with the same layout.
  - `packaging/pspdecrypt-pboot-seed.patch` (2 lines, the key seed of the `PBOOT.PBP` updates), applied with `git apply` after the checkout of the pinned `pspdecrypt` in `release.yml` (Linux and Windows) and `scripts/android_build_deps.sh`, published next to the source archive and cited in `licenses/pspdecrypt-SOURCE-OFFER.txt`.
  - `scripts/release_guard.py` also refuses folders named `ULKS46236`, `ULJM05836` and `ULUS10538`.
- US editions (round 48, v0.4 step V2): the US disc 1.00 (`us100`, ULUS10538) and the US PSN 2.00 (`us200`) prepare, build and run.
  - `game/editions/us100.h` and `us200.h` (addresses only), written by `scripts/edition_study/s12_table.py` from `kr100.h` and the signature match of round 46 and reviewed by hand; every line that is not a unique identical-bytes match says how it was confirmed (the call context of each return address, the disassembly of the pack loader and of the PSN message window, which takes a sixth argument). `ES_NATIVE_CONFIRM_CROSS` (0 in KR, 1 in both US builds: they confirm with cross); the host swaps circle and cross when the player's wish differs from the edition's, and the exit dialog follows.
  - `<edition folder>/disc_lba.txt`: the prepare steps write the start LBA of DATA.TPA, STREAMI/STREAMS.TPA and STREAMV.TPA from the ISO9660 directory of the player's own disc (the retail layout for a folder or a data folder without the image); psprecomp `iofilemgr.c` reads it, and the KR 1.00 values stay built in (kr100 writes no file). `release_guard` refuses the file.
  - The kit manifest lists the wraps of every filled table (`editions`), `es_build.build_game(edition=...)` compiles the host with that edition's header and wraps, `scripts/android_build_deps.sh --edition`, `es_dev.py --edition` and the launcher CLI `--edition` prepare any supported edition; the preparer refuses a disc of another edition (`err.edition_mismatch`, five languages) and checks the sha256 of the decrypted module even with `--force`.
  - `scripts/check_scripts.sh` runs the routes of one edition (`ES_CHECK_EDITION`, `ES_CHECK_DATA`): the KR addresses of the pokes and polls are moved with the table; the button-style capture checks stay KR-only (the glyph rules are KR's).
  - `check_scripts.sh` takes `scripts/<route>_<edition>.script` when it exists: `speed_play_32t_us200.script` (the PSN mode list reaches 3.2T in two presses, not five).
  - Not yet: the Xbox/Switch button looks do not repaint the US menus (rules need a dump of those builds); `jp`, `kr102`, `us101` are still refused; no selector in the launcher or the Android app (round 50).

### Changed

- Android: the automatic upscaling of new textures comes off by default (turn it on in Textures). Whoever already chose keeps the choice; the PC is unchanged.
- choosing the update in the launcher now opens a file picker that shows `PBOOT.PBP`, with a hint on what to open (the update folder, `ULKS46236` or `ULUS10538`); on Android the button and a notice say to choose the folder that holds `PBOOT.PBP`. The setup text no longer says that only the Korean disc is accepted.
- `Ui.play_items` row `other_disc` opens `setup` with `setup_back` (back returns to `play`, nothing changes; the first run still has no back). The in-game options dialog takes the tab of each option from `OPTION_TABS` of `launcher/es_gui.py` (`scripts/gen_opt_text.py` reads it with `ast`; `es_opt_def.tab/pos`, `es_opt_tab_str`, `ES_OPT_KB_TAB/POS`), shows only the tabs that have rows in the build, and puts "Open the launcher" at the end of every tab. Tests: `test_setup_sequence.py` (`OtherDisc`), `check_scripts.sh` routes `options` and `keymap`.
- `Ui.set_iso` accepts any `es_edition.DISC_IDS` id; setup screen row 2 is the optional update, enabled only for a valid image of an edition that has one (`kr100`, `us100`), checks `update_edition(pb).base == iso_edition`, and `Ui.prepare_stages` runs base then update with one progress bar (`App.start_prepare`). Android: `IsoExtractor.peekEdition`, `UpdateInstaller.peekEdition`, `Edition.updateOf`; one `PrepareJob` runs disc then update. `recomplauncher.json` unchanged (optional inputs are not in the schema). Test: `launcher/tests/test_setup_sequence.py`.

### Removed

- The 1.02 mix: `game/update_overlay.c`, `EMOTIONALSENSE_UPDATE`, `EMOTIONALSENSE_UPDATE_MASK`, the `update` option (launcher, `recomplauncher.json`, texture scratch folders, Android) and `<data>/update/`. The update is the `kr102` edition now.

### Fixed

- the game no longer crashes after a few minutes sitting on the title screen.
- `allegrexrecomp` treated a `jalr` as a terminal instruction, so a body whose last instruction was a `jalr` ended without the fall-out into `fn->end` (the epilogue: `lw ra / jr ra / addiu sp,16`) and left the stack pointer 16 bytes lower on every call; `user_main` leaked its 256 KB stack in ~4.5 minutes and overran the stack of `sound_poll_thread` (`indirect call to 0x31000000`). A call that ends a body whose return site is the middle of another body now gets a label and a `psp_at_<addr>` thunk, so the fall-out reaches it. Generated C changed by 1 function (kr100, jp, us100, us200), 2 (us101) and 3 (kr102). Test `check_call_ends_body` in `psprecomp/tests/test_emit.c`.
- the opening video of the American editions (the PM Studios clip) no longer stutters.
- `hle_djmax.c` `rb_free_pkts` dropped half of the queued MPEG audio whenever more than 1 MiB was held and the game had not read audio yet; for the 2.2 MB US opening clip that happened during the first fill, before the game's first AU, so the audio the video clock follows was lost and the clock jumped (AU gaps 0/1/2 vblanks, 4.6 s of real time for 14.9 s of PTS, 156 `dropped` lines). The drop now waits for 30 video AUs taken with no audio read (`g_aus_no_audio`), which keeps it for the BGA. Opening: 14.63 s for 14.88 s, 98% of the gaps at 2 vblanks, no `dropped`; kr100, kr102 and jp unchanged. See `docs/mpeg-psmf.md`.
- the launcher's incremental build ignored headers outside `psprecomp/include`: a `.c` was not recompiled when only `psprecomp/src/**/*.h`, `game/**/*.h` (the edition tables), `game/**/*.inc`, the generated `djmax_*.h` or `generated/version.h` changed, so an executable could keep an old version string or old addresses. The stamp of every object now includes a hash of all `.h`/`.inc` of the kit runtime, of the generated C folder and of `version.h` (any change rebuilds everything). Test `test_build_stamp.py`.
- every function the host wraps (`ES_FN_*`, linked with `--wrap`) is now reached by all calls to it. `allegrexrecomp emit` takes `--extern <hexaddr>` (repeatable) and writes each such function alone in `djmax_ext_<ADDR>.c` (a `--wrap` only redirects references the object does not define, and the generated unit that defined a function also called it: `SOUND_START_A`, `AES_BLOCK`, `JUDGE_INIT`, `PLAY_MARK`, `LIST_DRAW`, `LIST_BADGE`, and `PACK_LOAD` in us200/kr102, whose wrap never ran). The list comes from the kit manifest / the edition table and is part of `launcher_stamp` (`wraps`) and of Android's `.recomp_stamp`, so prepared editions regenerate. `scripts/check_wraps.py` checks a generated tree; `test_emit` covers a self-calling wrapped function and no longer reads an uninitialised `emit_opts`.
- after a new version of the program, the launcher no longer asks for the disc again when it is already extracted here (for example only the Japanese or American edition): every edition whose disc is on disk is rebuilt without asking, the one played last first. The same for `--run`.
- on the Japanese and the USA 1.01 editions the speed in tenths (AV 2.3) now also shows in the bar at the top right of the song list, not only at the bottom left.
- the play screen of the launcher no longer runs past the bottom: disc and save actions (prepare another disc, prepare an update, back up the save, open the save folder) are on a "Disc and save..." screen, and a long list scrolls.
- `game/speed.c` set `g_pill_vb`/`g_badge_vb` only in the `--wrap` of `ES_FN_LIST_DRAW`/`ES_FN_LIST_BADGE`; `--wrap` redirects only references the object does not define, and in `jp` and `us101` all calls to those two functions are in `djmax_funcs_024.c`, which also defines them, so the wraps never ran and the overlay never painted. The list now counts as drawn from its first tick (`djmax_speed_tick`; `patch_fill`/`pill_patch` still check the sprite's own pixels). The geometry (pill search column and rows, badge patches, read rectangles) moved from `speed.c` to `ES_UI_*` in `game/editions/<key>.h` (all six measured the same). The other wraps with calls inside their own file (`SOUND_START_A`, `JUDGE_INIT`, `AES_BLOCK`, `PACK_LOAD`, `PLAY_MARK`) are listed in `docs/editions.md`. Launcher: `Ui.play_items` is Play, update notice, Edition, Options, `manage`, Quit; `Ui.manage_items` has the rest; `Ui.item_window` limits `_items` above the footer; `App.ask_dir` uses `askopenfilename`; `welcome.update_dialog`, `welcome.update_hint`, `main.manage` in the five languages.
- the preparation screen only accepted the Korean disc and kept asking for the image; it now accepts the Japan and USA discs (and the USA PSN one), and asks for the update (Korea 1.02, USA 1.01) right after the disc, preparing both in one go.
- making the AI texture pack could stall for up to 10 minutes on one song; the game could also freeze the same way on a rare loading path.
- `make_kit.py` copies the per-edition glyph rule files (`game/editions/*.inc`) into the kit: a host built from a kit failed on the first include of `editions/<key>_glyphs.inc` (found preparing the Japan disc with the launcher CLI; the kit of round 48b had not been tried after the glyph files existed).
- Xbox, Steam Deck and Switch looks on the option screen (KR and US editions; found on the Japan disc in round 49): the letters of the footer buttons (Cancel / OK) lay on their side; the glyph rule had the wrong quarter turn (`rot 3`, now `rot 1`).

## [0.3.1] - 2026-12-03

- **Fixed:** at a high frame rate, the purple side long notes of 3.2T, 4.2T and 6.2T no longer make their tail jump, and the white bar line no longer jumps as it appears at the top.

### Fixed

- High frame rate and the bar line (round 0.3.1-b): it is alone of its texture on the lane, so the "enters at the top with the texture of a unit that moved" rule never caught it; its first frame sat still and the next was 4.75 px lower (8 of 8 bar lines of a run). `hfps_plan` now remembers the signatures (texture, columns, height) of the short lane units for ~10 s and moves a new unit with one at the top from its first frame (bar line units off by more than 1 px from the next real frame: 8 of 10372 to 0). `EMOTIONALSENSE_HFPS_V031B=0` turns it off. Test in `psprecomp/tests/test_hfps.c`.
- High frame rate and the lateral long notes of 3.2T, 4.2T and 6.2T (round 0.3.1), two causes in `hfps_plan`: (1) the tail cap entering at the top has the key of the 2 px edge at the bottom of the note already on screen and, first in the list,
  took its only match (59 px away, inside `MAX_STEP`); the edge that really moved stood still for a vblank and jumped 4.5 px. The matcher now sweeps four times (key, then loose), first with candidates whose error against the expected step
  (still, the lane's step, the last step) is at most 16 px, then with any. (2) A body reaching the bottom clamp (`line_y + 8`, 207): the frame it got there nothing matched and its top edge (the tail) stood still, and the frame before both edges
  were extrapolated past the clamp. Now a unit at the clamp whose top moved by the lane's step is a top-edge grower, a tall lane unit about to cross it moves with its bottom stopped at the clamp (`grow` 3, `capy`), and a body that spans
  the lane does not move. Units of the lateral texture more than 1 px from the next real frame, 2 runs per version, gamescope headless 90 Hz, scale 3: 4.2T 70 to 49 of ~2000 (bottom 38 to 20), 6.2T 53 to 45 of ~1680 (bottom 25 to 15);
  4B "Leave me Alone" 82 to 76 and 132 to 127 of ~9100; `gameplay_fast` unchanged (1 and 2 of ~19760); 0 raw presents in the motion and 0 steps back of T. Left: the first frame or two of a note entering at the top (4.5 px for one vblank).
  `EMOTIONALSENSE_HFPS_V031=0` brings back the 0.3.0 planner. Test in `psprecomp/tests/test_hfps.c`; routes `scripts/mode_42t_stick.script` and `mode_62t_stick.script`.
- CI: the `mingw` job also runs `scripts/check_win_syntax.py` (round 0.3.1): `-fsyntax-only` over the 44 kit sources (`psprecomp/src`, `src/hle`, `game/`) with the llvm-mingw pinned in `release.yml` (new `LLVM_MINGW_UBUNTU_SHA256`, the ubuntu
  build of the same release; cached), for x86_64 and aarch64, because gcc-mingw's headers declare `usleep` and `strcasestr` and the Windows kit's do not (the 0.3.0 release failed on both). With the old `usleep` line back it fails.
- `scripts/measure_hfps_units.py` prints the next frame's edges and takes `--top` and `--clamp` (grow 3).

## [0.3.0] - 2026-12-02

- **VRR detected on more Linux desktops.** `--vrr auto` now also reads KDE Plasma, gamescope (Steam Deck game mode), sway, Hyprland and COSMIC, besides GNOME; the log says which source answered.
- **Smoother than 60 fps.** On a 75, 90, 120, 144 Hz or faster screen (Steam Deck OLED included), notes and lanes now glide between the game's frames. Timing and score are exactly the same. It turns on by itself when your screen benefits from it.
- **A crisper picture.** Clean scaling to any screen size, optional anti-aliasing for smoother edges, and up to 8x resolution on PC.
- **High-resolution textures made by AI, on your own machine.** Optional: the launcher can build an AI-upscaled texture pack from your disc, on PC and on Android. The game still starts in seconds and uses little memory. Without the pack, textures can also be sharpened in real time.
- **Options that are easier to find.** The launcher and the Android app now group options in tabs (Video, Textures, Controls, Game rules, General). Switch tabs with LB/RB or LT/RT on a controller.
- **RecompLauncher:** settings for the AI texture pack, and a box to build it during setup.
- **Fixed:** long notes are drawn correctly with the smooth high frame rate (head, body and tail move together).
- **Fixed:** with Xbox, Switch or Steam Deck button symbols, the middle panel of the song list and the PLAY MODE SELECT screen no longer turn red, green or grey.
- Includes 0.2.2: starting the game from a frontend such as Quiver Launcher before it is set up now opens the launcher instead of an error.

### Added

- `scripts/measure_opening_ppsspp.py` (round 44): frame cadence of the opening in PPSSPP, in a throw-away profile, to compare with `EMOTIONALSENSE_TRACE_VBDT`. It showed that PPSSPP has the same long frames in the opening's stream change as we do (the game's own waits), so the scheduler was not changed.
- **The texture pack no longer holds the game back** (round 41g). The pack was decoded on one thread before the first frame (28 s on the Zenfone
  Max Pro M1 with 263 textures, 5.7 s on a PC). Now helper threads (`EMOTIONALSENSE_PACK_THREADS`, 3, low priority) read it while the
  game already runs on the original textures; each texture changes to its pack version when its file is ready, the render thread never
  waits, a file the game asked for goes first, and a file that becomes ready during a song waits for the next scene. Measured: Zenfone
  launch to first picture 28.2 s to 2.2 s, PC 5.8 s to 0.35 s.
- **Compressed pack files** (`<key>.estx`): BC7 on the PC (our own encoder, no third-party code) and ASTC 4x4 on the phone (ARM's astcenc
  5.7.1, Apache-2.0, pinned sha256, fast preset), uploaded to the GPU as they are. A quarter of the memory (phone: process 804 to 324 MiB, pack
  in RAM 670 to 202 MiB; PC pack 683 to 199 MiB), nothing to decode (pack ready 8.6 s to 1.3 s on the phone, 1.8 s to 0.14 s on the PC), a bit less
  on disk (PC 182 to 174 MiB, phone 250 to 174 MiB), picture within 42 to 48 dB PSNR of the PNG pack. The PC launcher compresses after every
  build and offers "convert" for a pack of PNG files (Options row, `--build-textures`); on Android the model's output is written as ASTC directly and
  the Textures tab has a "Converter pacote" button for an older pack (and for a BC7 pack copied from a PC). Packs of PNG files still work; nothing
  is converted behind your back. The textures the button rules repaint stay PNG. `EmotionalSense-P3-game --compress-textures <dir>`,
  `EMOTIONALSENSE_TEX_COMPRESSED=0`. docs/tex-upscale.md has the numbers.
- **Options in tabs** (PC launcher and Android app): Video, Textures, Controls, Game rules, General. Tabs switch with LB/RB **or** LT/RT on a
  controller (the labels follow the style of the controller in use: L1/L2, LB/LT, L/ZL), Q/E or Ctrl+Tab on a keyboard, and by touch on
  Android. The unused `options.texture_pack` string (it titled the 1.02-update folder dialog) is gone. CJK text now wraps at any character
  while keeping Latin words whole.
- The texture dump runs its routes side by side on the PC (`ES_DUMP_JOBS`, default one game process per 4 threads, at most 4): 125 s to 37 s, same textures.
- **The AI texture pack is optional and explicit.** At the end of Preparing (PC) or when the game is ready (Android) the launcher asks "Build now
  or later?" with the time estimated for the machine and the note that it can be cancelled and continued; "Later" goes to the Textures tab, which
  shows "Not built (N min)" with the button.
- The AI texture pack defaults to **avideo4** (Real-ESRGAN `realesr-animevideov3`, the small SRVGGNet Compact model, BSD-3-Clause) through
  the official `realesrgan-ncnn-vulkan` (pinned URL and sha256, downloaded on demand): any Vulkan GPU (NVIDIA, AMD, Intel, Steam Deck),
  every texture with one model, 286 textures upscaled in about 100 s on an RTX 3060 and 203 MiB on disk. TextureDAT2 through ONNX Runtime
  (CUDA 13 on Linux, DirectML on Windows, else the processor with the warning) stays as the Options row "AI texture quality": Maximum
  (`texpack_model` in `launcher.json`). A pack is made with one model (the marker records it); changing the model rebuilds the pack, and the
  growing-cache queue is upscaled with the pack's own model. Both launcher paths pad every texture with a reflected border: the Real-ESRGAN
  tool alone turns textures a few pixels high (the 1x1, 4x4 and 64x8 plain fills) into black.
- **Android: the pack is made on the phone** (card "AI textures"): the game runs the dump routes headless on a scratch copy of the save
  (a foreground service with a progress notification; keep the app open and the screen on, each route is a fresh game process), then
  `libes_texup.so` (our `android/texup/es_texup.cpp` with ncnn 20261020, CPU, BSD-3-Clause) writes the 4x textures into `files/textures`;
  the textures the game queues afterwards are processed the same way. Measured on a Zenfone Max Pro M1: 263 textures, dump 2553 s + upscale 593 s = 52 min, 251 MiB. Resumable and cancellable. The APK carries the 1.2 MB model, never
  anything from the game. `scripts/android_build_texup.sh` builds it (run after `android_build_deps.sh`).
- AI texture pack in the launcher, no longer hidden (`ES_TEXPACK_PROTO` is gone; Options row "AI high-res textures", `--build-textures`).
  Interface and track textures go through TextureDAT2 (CC BY 4.0) with ONNX Runtime, illustrations through waifu2x. Everything is
  downloaded on demand with a pinned sha256 (waifu2x, the ONNX Runtime wheel, the model from its author's release) and built on your
  machine from your disc. ONNX Runtime uses CUDA when the system has CUDA 13 and cuDNN 9 (Linux; the pinned PyPI wheel is a CUDA 13 build, and with an NVIDIA card but no CUDA 13 the screen says why it runs on the processor), DirectML on Windows (not measured
  yet), else the processor, which takes about an hour: the screen says so. `ES_ORT_PATH` points at your own onnxruntime.
- The pack grows by itself: with it on, the game saves the textures it used that the pack does not have to `<data>/texqueue`
  (`EMOTIONALSENSE_TEX_QUEUE`); the Options row then offers to upscale them into the pack. `release_guard` refuses `textures/`,
  `textures-dump/` and `texqueue/` folders.
- Final picture filter, `--present-filter sharp|nearest|linear` (`EMOTIONALSENSE_PRESENT_FILTER`; launcher option "Picture filter"
  on PC and Android). The default `sharp` is sharp bilinear: a whole-number nearest zoom, then linear to the screen size, so
  pixels stay crisp without the uneven columns that plain nearest gives on a window that is not a whole multiple (a Steam Deck
  is 2.94x). Exact multiples stay nearest. Works in the Vulkan direct present, the SDL copy path and the software renderer.
- Anti-aliasing by supersampling, `--aa off|ssaa2|ssaa4` (`EMOTIONALSENSE_AA`; launcher option "Anti-aliasing"): the game draws at
  the output scale times 2 or 4 and the picture is shown reduced with a box filter. Off by default. The reduction goes straight
  from the drawn size to the window rectangle in one pass (box halvings while the half still covers the window, then one linear
  step), with no second enlargement, so it is not blurrier than plain scaling. The Android launcher warns when scale times the
  AA factor passes 2x (heavy on mid-range phones).
- `--internal-scale` goes up to 8 on PC (auto is now the screen height over 272, so 1440p is 6x and 4K 8x); on Android it stays 4.
- `renderer.log` records the picture filter, the anti-aliasing and the scales.
- High frame rate cadence on a normal compositor (KDE Wayland, FIFO): the presenter no longer keeps its own clock between
  refreshes. On a FIFO swapchain the present call paces it, every refresh gets a frame (an extra, or the same frame again where
  nothing moves), and the extra's phase is taken when the picture will reach the screen. Before, 60 to 75 frames a second were
  shown, unevenly; now 75, with 99.7 % of the intervals at 13 ms. The performance log has the interval histogram (`perf-gaps`).
- Variable refresh rate, `--vrr auto|on|off` (`EMOTIONALSENSE_VRR`; launcher option "Variable refresh rate (VRR)" on PC and in the
  RecompLauncher manifest). On a FreeSync / G-Sync screen with VRR on in the system, GNOME's compositor already follows the
  presents of a full-screen Vulkan window: measured on a 40 to 75 Hz LG UltraWide, the screen showed a frame every 16.7 ms (the
  game's 59.94 Hz, 98 % of the intervals within 16.0 to 17.5 ms) where a fixed 75 Hz screen shows 13.3 and 26.7 ms in turn.
  `auto` detects it on GNOME (Linux) and `renderer.log` says what it found and why when it cannot tell (KDE, X11, Windows,
  Android); with high frame rate on, the extras stay at the screen's maximum rate. Android ignores it.
- `EMOTIONALSENSE_PRESENT_WAIT=1` (Vulkan direct present, diagnostic): times when the compositor says each present reached the
  screen, as `perf-shown` lines in the performance log (`VK_KHR_present_wait`).
- `--internal-scale auto` reads the final size of a full-screen window (the output's), not the initial window: 1080p is 4x
  from the start, no longer 2x stretched.
- `--internal-scale native` (launcher "native"): on the Vulkan direct present the frame is drawn at the size of the picture on
  screen (1906x1080 on a 2560x1080 screen, 3.97x), so nothing is scaled afterwards; sharper than 4x reduced to 1080 or 3x
  enlarged to it. Not on Android, not with the SDL copy path or the software renderer (they use the whole number above).
- High frame rate, `--high-fps off|on` (`EMOTIONALSENSE_HIGH_FPS`; launcher option "High frame rate" on PC, in the
  RecompLauncher and on Android). The game stays at 59.94 Hz; on a 75, 90, 120, 144 or 240 Hz screen the Vulkan direct present
  draws the frame again at each refresh with the lane's notes and bar lines moved on by BPM x speed x time since the frame
  (extrapolation, no frame held back, so no extra latency), cut at the judgment line. The renderer keeps a journal of each
  frame's draws and replays it from the colour and depth the frame started from; what is not the lane repeats (menus can follow
  with `EMOTIONALSENSE_HFPS_MENUS=1`). Timing, audio and score are untouched, and on a 60 Hz screen nothing is kept or drawn. Off by
  default; needs the Vulkan direct present (on PC the option asks for it). See docs/high-fps.md.
- High frame rate effects, `--high-fps-effects off|on` (`EMOTIONALSENSE_HIGH_FPS_EFFECTS`; launcher "High frame rate: effects" on
  PC, in the RecompLauncher and on Android; on by default): the HUD effects animated in position, size or transparency (the
  judgment, the combo, the rings of a hit) are drawn between the guest frame before and the one shown, about one frame late, while
  the lane stays extrapolated with no delay. Flipbook frames and what appears or disappears stay as the game drew them.
- `EMOTIONALSENSE_HFPS_SHOT_EXTRA=both` captures three consecutive presents of one run with the guest's own frame beside each, and
  `scripts/measure_hfps_shots.py` measures where the lane's objects sit in them (no game data in the script).

- Texture upscale, `--tex-upscale off|lanczos` (`EMOTIONALSENSE_TEX_UPSCALE`; launcher "Texture upscale" on PC, in the RecompLauncher and on
  Android; off by default): textures that come back and have no file in the texture pack are enlarged 4x with a Lanczos filter on a
  helper thread and swapped in a moment after they first show; the pack always wins. Chosen over MMPX and Anime4K-lite by a
  measurement against an AI pack (docs/tex-upscale.md).

- RecompLauncher (`recomplauncher.json`): Video settings "AI texture pack" and "AI pack quality", and a setup tick (off by default, with the
  Real-ESRGAN licence) that makes `--prepare` also build the pack. `--prepare --build-textures` now works together: it prepares, then builds the pack
  (`--progress-lines`: preparation 0 to 0.5, pack 0.5 to 1).

### Changed

- The texture classes (track / interface / illustration) of the Maximum pack are worked out on the player's machine from the dump and kept in
  `<data>/tex_classes.txt`; `texpack/tex_classes.txt` and `texpack/tex_class_overrides.txt` (lists of the game's texture keys) are gone
  from the repository, and `release_guard` refuses files of texture keys and `.estx` in any package. 3 of the 276 textures change class
  against the old list (only the Maximum profile uses classes); an optional local `<data>/tex_class_overrides.txt` takes the player's exceptions.
- High frame rate is `--high-fps auto` by default: on for a fixed refresh screen above 62 Hz, off on a 60 Hz or VRR screen; the decision and
  its reason are in `renderer.log`. The lane step constant K is 48.0 (was 51.6, 7 % ahead of the notes). Wayland: the
  `Failed to load plugin 'libdecor-gtk.so'` message is gone (the cairo plugin is used on its own).
- High frame rate: while something moves every present is drawn from the newest journal for the time it reaches the screen
  (phase from the acquire plus one refresh on FIFO, up to 2 vblanks), not the raw guest frame with extras between. The raw frame is
  at least a refresh old when it appears on a FIFO screen, and the extra drawn right before the next real frame stalled the lane for a
  refresh. An extra is no longer drawn from a journal that was published while the present waited for its image.

### Fixed

- High frame rate no longer makes the notes shake on a Steam Deck in game mode (gamescope): the lane's place came from "acquire + one refresh", but gamescope's swapchain has 3 images and the picture shows two refreshes after the acquire, so the phase hit its cap and the lane went back and jumped when a guest frame came late. With `VK_KHR_present_wait` (on by itself with high fps, except Android) the phase now comes from the time the screen showed the previous presents, and each present moves the lane by 0.5 to 1.5 times the time that passed (it never goes back). `renderer.log` records the display rate and where it came from, gamescope, the present mode and the image count; `EMOTIONALSENSE_PHASE_LOG` + `scripts/measure_phase.py` measure it.
- High frame rate no longer shows raw frames in the middle of the motion (second part of the Steam Deck fix): the planner lost the lane's note in one guest frame of 6 or 7 (its drawn size or texture coordinates changed a little), and those frames were shown without extrapolation, 1.5 to 2 frames behind the rest, so the notes stepped back and jumped. The note is now followed through those frames, and when a frame still has nothing to extrapolate the last extrapolated image is held for a refresh or two instead of the raw one. `scripts/measure_phase.py` now counts the raw presents in motion.
- High frame rate no longer draws long notes wrong (round 42e3): the game clamps a long note's body quad at the edge of the lane (the top while it enters, the bottom while it is held), so its size changed every frame, it never matched the frame before and its moving edge lagged up to two frames behind its caps. Such a body now moves by its free edge only, and a piece of a note that enters at the top moves with the lane in its first frame too. On "Leave me Alone" the units of the note texture off by more than 1 px from the next real frame went from 22.6 % to 2.75 % (22.8 % to 3.05 % holding the keys); the normal notes are untouched (`EMOTIONALSENSE_HFPS_GROW=0` compares). New: `scripts/freestyle_4b_long.script` (and `_cross`, `_hold`), `scripts/measure_longnote.py`, `scripts/measure_hfps_units.py`.
- VRR detection under gamescope also looks at the session's other X displays when the game's own has no `GAMESCOPE_VRR_*` properties (a game started by Steam runs on the second Xwayland, and the properties may only be on the primary one); the log says which display answered (round 42e3).
- Building the AI texture pack on a Steam Deck stopped at the end with `failed: <key>.png, ...`: realesrgan-ncnn-vulkan on the
  Deck's GPU (RADV) gives no output for the 1x1 to 4x4 plain-colour fills. A texture the tool returns nothing for is now enlarged 4x
  with Lanczos instead (a plain fill looks the same either way) and named in the log; the pack is finished.
- Building the AI texture pack from the Linux AppImage or tar.gz failed on SteamOS, Arch, Fedora and others with
  `CERTIFICATE_VERIFY_FAILED ... unable to get local issuer certificate`: the bundled OpenSSL (built on Ubuntu) looks for
  certificates only in `/usr/lib/ssl`. Downloads now also load the system's certificate bundle (`/etc/ssl/certs/ca-certificates.crt`
  and the other usual places), and on a system with none of them the certifi bundle packed with the Linux launcher
  (MPL-2.0); verification stays on, and every file is still checked against its pinned sha256.
- **Song list panel and PLAY MODE SELECT no longer tinted by the button symbols** (round 41f). The dark translucent centre panel of the song list
  (and the full-screen dim of PLAY MODE SELECT) is a few texels from the middle of the OK disc stretched over the screen; with Xbox letters
  (or a cross on PlayStation with the confirm swap) the new symbol covered that middle and the panel came out red, green or light grey. The
  Vulkan renderer now draws such a fill from the texture as the game made it. Present since the symbols (round 36), so 0.2.x is affected.
- `scripts/build_launcher.py` stops when `import tkinter` fails: a package built by a Python without Tk opened to a traceback.

## [0.2.2] - 2026-12-02

A fix for frontends that start the game directly, such as Quiver Launcher.

### Fixed

- Started with `--run` before the game is prepared, or with `--prepare` and no disc, the program now opens the launcher window (pick
  the disc, prepare, play) instead of stopping with "--iso is required the first time". Without a display or without Tk the old
  message and exit code 2 stay, for scripts and CI.

## [0.2.1] - 2026-12-01

Android at a steady 60 fps with clean audio on a modest phone (Snapdragon 636, Adreno 512): direct Vulkan present,
preemption of long guest computations, the GE, file reads and video decoding off the guest CPU, an asynchronous GE,
native decryption of the game data and a faster allocator; touch controls that no longer blink, an analog slider,
the app icon, and preparing that survives the launcher being rebuilt. The PC gets the same lighter CPU path.
**Run PREPARE again after updating**: the generated C changes.

### Added

- Vulkan direct present: the overlay that reads the frame (the speed pill and badge on the song list, the pause pill) now reads only the
  few rectangles it needs from the GPU and uploads only those, instead of reading, copying and comparing the whole frame every presentation
  (2 MB at 2x, ~100 MB/s on an Adreno 512). The picture is identical.
- Performance log: `pub_wait_ms/s` (the guest thread waiting for the GPU to finish the previous frame) and `gpu_ms/frame` (GPU time per
  stage, average and maximum, from timestamp queries) for finding where a frame's GPU time goes.
- **Performance log** (`EMOTIONALSENSE_PERF=1`, `--verbose`, or "Performance log" in the Android launcher): one line a second
  with the frame rate, CPU handovers between guest threads, audio underruns and queue depth, plus the firmware calls and threads
  that cause the most handovers; on Android it goes to logcat and to `logs/perf.log`, and the launcher can share it with
  `renderer.log` (system share sheet, no new permission).
- Vulkan direct present (default on Android): up to three frames in flight. The guest thread no longer waits for the GPU after every batch
  (it waited ~45-110 ms per second on a PC), only when it reuses the slot three submits back; the PC default (copy) is unchanged.
  `EMOTIONALSENSE_VK_INFLIGHT=0` restores the wait.
- Android: guest threads get a better priority and a 1 ns timer slack, a Performance Hint (ADPF) session reports each frame's
  work against the 16.68 ms target (API 33+), and the logs say what the system accepted.
- Experimental, off by default: `EMOTIONALSENSE_MIN_DELAY_US`, `EMOTIONALSENSE_HOST_TICK_US` (fewer thread wakeups) and
  `EMOTIONALSENSE_PIN` (core affinity); the Android launcher has one switch for the first two.

- **Direct present (Vulkan)**: the window can be a Vulkan window and the frame stays on the GPU (copy into a "front" image,
  blit into the swapchain with the aspect kept, host overlay as a texture), instead of GPU -> host memory -> SDL texture -> GPU.
  On a phone that read-back was the cost (reading memory the GPU wrote runs at about 100 MB/s on an Adreno 512: 64 % of the guest
  thread at 1x, and the same again for the scaled frame at 2x). **Default on Android; on a PC the default is unchanged (`copy`)**:
  `EMOTIONALSENSE_VK_PRESENT=direct|copy`. With it the 1x framebuffer is no longer uploaded from and written back to guest
  memory (as at 2x and up); a failure at any step falls back to the copy path and says why in `renderer.log`. The presenter
  sleeps on a condition (a frame, a resize, the window closing) with no timed polling; the performance log shows the present
  mode, frames shown per second and the presenter's time per frame.
- Crash reports name the game module on Android too (the module table was full of system libraries before it) and add the
  caller's address (`native lr`) on aarch64.
- Android: the launcher keeps the screen on while it prepares the game (extraction and compilation).
- Android: the app has its icon (adaptive, from the same drawing as the desktop one, `scripts/android_icons.py`).
- The GE runs display lists (and the renderer presents) and file reads run without holding the guest CPU, as the PSP's GE and disc run beside its CPU: the sound threads keep running while a heavy screen is drawn or a song is loaded, which removes the breaks in the menu music on phones (`EMOTIONALSENSE_HOST_WORK=0` restores the old behaviour).
- Asynchronous GE: a GE thread runs the display lists beside the game, as the PSP's GE does (the game builds the next commands while the previous ones are drawn, on another core); DrawSync, ListSync and the present wait for it. `EMOTIONALSENSE_GE_ASYNC=0` restores the synchronous GE.
- Video (H.264) decodes and converts without holding the guest CPU, with FFmpeg slice threads; big textures are decoded on helper threads (`EMOTIONALSENSE_TEX_THREADS`), with the same result texel for texel.
- The game's data decryption (Rijndael, `0x81294`) runs as native code on the game's own tables and keys: it was a fifth of the CPU of a song's loading on a phone. Checked block by block against the recompiled one (`EMOTIONALSENSE_AES_CHECK=1`, 131072 blocks, none differ).
- Faster user-memory and VPL allocator (no linear scans; low placement is a first fit over the free gaps; the game holds thousands of small blocks): less CPU in menus and loading, where it starved the sound threads on phones. Placement is unchanged.
- Android: preparing recompiles the game to C again when the recompiler changed (a launcher update); it used to keep the C of the first preparation as long as it existed, so changes to the generated code (the preemption of the sound threads) never reached the phone.
- Android: preparing and installing the game module run in a foreground service with a progress notification: they survive the launcher being rotated, rebuilt, sent to the background or the screen going off, and the launcher shows the running job, its log and its progress when it comes back.
- Android: the two analog touch buttons (A◄, A►) are now one slider for the PSP stick, left/right only: drag the knob, the
  stick follows the finger past a small dead zone and returns to the centre on release.
- Android: the touch controls no longer blink or vanish during play. They are drawn by the CPU on their own half-size surface
  above the game, only when what they show changes; on an Adreno 512 every GPU-drawn buffer of the app's interface came
  out one with the controls and one empty. Lifecycle events still ask for a redraw and are logged (`overlay: ...` in logcat).

### Changed

- **Preemption at loop back-edges.** The PSP's kernel is preemptive by priority; here the CPU changed hands only inside firmware calls, so a
  guest thread that computed for 150 to 300 ms (loading a song) kept the sound threads waiting and the audio ring ran dry (clicks and
  cuts in the transitions, worst on a phone). The generated code now tests one flag at every backward branch; a waiting thread of strictly
  better priority raises it once the running thread has held the CPU for 3 ms, and the running thread yields and takes the CPU back when
  that thread is done. Not applied with interrupts masked, inside callbacks and interrupt handlers, to the host's own loop, or with the
  virtual clock (the deterministic runs are unchanged). `EMOTIONALSENSE_PREEMPT=0` turns it off, `EMOTIONALSENSE_PREEMPT_US` sets the
  limit; the performance log has `preempt/s` and `hold_max_ms`. **The generated C changes** (the kit's recompiler emits the flag test),
  so PREPARE has to run again after the update.
- Vulkan renderer: above 1x the bilinear filter uses the GPU's sampler instead of four manual texel reads (at 1x it is unchanged, byte for
  byte). The picture differs only by rounding; the GPU time per frame drops on a mobile GPU.

- The window's presenter sleeps until a frame exists instead of polling every millisecond (about 7 % fewer kernel context
  switches on a PC; the game's own polling is unchanged), and the scheduler no longer makes wake-up calls nobody is waiting for.
  A one-waiter baton (`EMOTIONALSENSE_BATON=targeted`) exists as an experiment and is off: it changes thread order.

- **Less CPU on the gameplay screen** (found on a phone: one core at 100 % and the game at 26-30 fps on a Snapdragon 636).
  Measured on a PC with the Vulkan renderer, a song with the background video playing: CPU time per frame 3.1 ms -> 1.2 ms,
  start-up CPU 4.0 s -> 1.25 s; the picture and the saves are unchanged.
  - The renderer hashed the whole texture on every draw that used it (25 GB of memory read in 1,700 frames, mostly the 512x512
    video texture). The hash is now remembered per texture and recomputed only when the guest writes its memory: the memory
    layer counts the writes of the pages that a cached texture covers (`psp_mem_stamp`, `psp_mem_note_write`). The value is the
    same as before, so the texture-pack and dump keys do not change. `EMOTIONALSENSE_TEX_HASH_CACHE=0` turns it off,
    `EMOTIONALSENSE_TEX_HASH_CHECK=1` hashes again on each hit and logs the stale ones (none in any route).
  - The video's YUV to RGB conversion (`sceMpegAvcCsc`) does the edges once per row, shares the chroma of two pixels and uses
    tables for the products; a picture asked for again is copied instead of converted again. Same pixels (unit test
    `avc_csc` against the old formula).
  - The system memory allocator walks the blocks in address order once instead of rescanning the table for every block in the
    way (thousands of small blocks cost about 150 us per allocation); same addresses as before.
  - The depth buffer is read back into guest memory only when a draw of the batch wrote it.
- **Framebuffer copies and staging memory (Vulkan)**, from a phone profile where `memcpy` was a third of the guest thread:
  - The staging buffers the CPU reads back (colour and depth) now prefer cached host memory even when it is not coherent
    (invalidate before the read, flush after the write, ranges rounded to 256 bytes); on mobile GPUs the coherent fallback is
    uncached memory, where CPU reads are very slow. Buffers the CPU only writes are unchanged. The memory types and the one
    chosen for each buffer are listed in `renderer.log`; `EMOTIONALSENSE_STAGING_CACHED=0` restores the old choice.
  - The upload of the guest framebuffer and depth buffer into the renderer is skipped when the renderer already holds that
    region and the guest has not written it since (two colour staging slots, one per double-buffer target; 8888 only). On a PC
    that is 783 KB per frame down to nothing after the first two frames; the check `EMOTIONALSENSE_UPLOAD_CHECK=1` compares every
    skipped upload with guest memory (no difference in any route). `EMOTIONALSENSE_UPLOAD_SKIP=0` turns it off.
  - The window's presenter copies the newest frame once instead of twice when the host overlay is on.
  - The performance log has the renderer's flushes, bytes uploaded and written back per second and the bytes copied for the window.

## [0.2.0] - 2026-11-25

Android arrives (arm64, built on the phone from your own disc), with the Respect speed system (Auto
Velocity in steps of 0.1), button symbols for PlayStation, Xbox, Steam Deck and Switch, analog triggers in
the .2T modes, ZSO images, RecompLauncher support and in-place AppImage updates.

### Added

- **Android (arm64)**: an APK that prepares the game on the phone from the player's own disc image (Storage Access Framework),
  with the same pipeline as the PC (disc extraction, pspdecrypt as a separate program, recompilation, an on-device compiler from
  the APK's kit) and loads the result as a library; touch controls; the launcher's options, including the button symbols and the
  2T triggers. The APK carries nothing from the game (`scripts/release_guard.py` checks it) and is signed with the project's
  release key: a release without the signing secrets fails instead of shipping a debug-signed APK.
- The pspdecrypt source next to the packages is `pspdecrypt-source-<rev>.tar.gz` (was `-src`).

- **RecompLauncher, round 37**: `button_style=auto` starts from `RECOMPLAUNCHER_PAD` (`xbox` / `playstation`) before any controller
  is seen (a connected controller and a named style still win); `RECOMPLAUNCHER_MODE=bigpicture` with Start in "Last" opens
  in full screen; `recomplauncher.json` has rows for the button symbols and the 2T triggers; `prepared.json` is removed when a rebuild starts,
  so an interrupted build never looks finished; the source tarball is `emotionalsense-<version>-source.tar.gz` (was `-src`).

- `PSPRECOMP_GE_CENSUS=1` (test aid): the GE report lists every command the interpreter does not decode, per game scene, with how
  many carried a non-zero argument; `EMOTIONALSENSE_TRACE_VBDT=<from>-<to>` prints the guest clock step and the firmware calls per vblank.
  Measured in 29 routes: the game uses no texture-coordinate generation, block transfer, stencil or colour/alpha mask
  (`docs/technical.md`), so none was implemented.
- The speed check of `scripts/check_scripts.sh` runs on a save built by the routes (`scripts/dump/profile.script`), not on the player's
  save, and measures the scroll by contrast and by fitting each beat line's path: five passes in a row agree within 1 % (a measure out of the 1 % limit is repeated once).

- **RecompLauncher support**: `recomplauncher.json` ships at the top of every package and at the root of
  the AppImage. RecompLauncher compares an .iso with the Redump dump (its verified badge; the game's own check still decides), builds
  the game window-less with `--prepare --progress-lines` (`progress <0..1> <step>` lines; an already
  prepared game answers at once), keeps everything in its data folder (`--data`), starts it with `--run`
  and shows the launcher options on the game's page. Without the new flag nothing changes.
- **ZSO images** (`ZISO`, the LZ4 variant of CSO: `maxcso --format=zso`) are read in place like CSO,
  with a pure Python LZ4 block decoder (no new dependency); the "ZSO not supported" message is gone.
  Tested byte for byte against the ISO, with blocks from the reference `lz4` compressor.

- **Speed system** Respect (default) or Original (`EMOTIONALSENSE_SPEED`, `--speed`, launcher row): Auto Velocity,
  R and L in steps of 0.1 from 1.0 to 7.0, the chosen number is the apparent speed on every song (lane speed =
  speed x 100 / the chart's first tempo; tempo changes inside a song keep the game's proportion); a label `AV 2.3`
  replaces the game's speed sprite, which only has art for .0 and .5. The chosen speed is remembered between
  songs and sessions in `<data>/es_speed.json`; the game's own index byte always holds a valid value (`docs/speed.md`).
- **MISSION always plays Original**: in the mission mode the Fever, scoring and speed options do not apply (the
  missions are written for the PSP rules); no Respect record is written for a mission.
- `EMOTIONALSENSE_SHOT_OVERLAY=1` puts the host overlay into captures (test aid).
- **Speed in tenths in the song list and the pause menu** (Respect): R and L in the list step by 0.1, and the list's header
  pill, its "SPEED" badge and the pause menu's pill show `AV 2.3` (the host paints over the digits of the game's sprites, which
  only have art for .0 and .5). The save keeps receiving only what the game writes (byte-identical `SD.BIN` for the same inputs).
  The EFFECTOR menu (the list's triangle) steps its SPEED slot by 0.1 as well, with the same shared value; R / L during the song
  were already steps of 0.1 in every style (4T, 6T, 3.2T, 4.2T, 6.2T).
- **Button symbols** (`button_style`: auto, playstation, xbox, steamdeck, switch; `EMOTIONALSENSE_BUTTONS`, `--buttons`, launcher
  row): the game's button prompts and the launcher's footer and hints show the buttons of the chosen pad (Xbox letters coloured,
  Steam Deck white, Switch positional B A Y X), composed with the confirm button. `auto` follows the controller used last
  (`SDL_GameControllerGetType`, the Steam Deck by its ids or `SteamDeck=1`; Windows/XInput is Xbox). Face buttons are read by
  position on every pad (`SDL_GAMECONTROLLER_USE_BUTTON_LABELS=0`). Vulkan only (`docs/buttons.md`).
  The pills the game draws for the buttons follow the style too, whatever the confirm button: SELECT is the View icon (two
  overlapping squares) on Xbox and Steam Deck and a minus on Switch, and the shoulder pills read L1 / R1 (PlayStation and
  Steam Deck), LB / RB (Xbox) or L / R (Switch); the icons and letters are drawn by code (PlayStation keeps the word SELECT).
  START has no pill in any screen reached, so the Menu icon / plus are only in the table.
- **Triggers in the .2T modes** (`triggers_2t`: stick (default) or lr; `EMOTIONALSENSE_TRIGGERS_2T`, `--triggers-2t`, launcher row):
  LT / RT are the analog stick's left / right in 3.2T, 4.2T and 6.2T songs; the keyboard's E / R always are. `lr` is the 0.1 behaviour.
- **AppImage updates**: the AppImages carry their update information
  (`gh-releases-zsync|burnermanx|emotionalsense-p3|latest|EmotionalSense-P3-*-<target>.AppImage.zsync`) and each
  release publishes the `.zsync` next to them, so AppImageUpdate and similar tools (Gear Lever, AppImageLauncher)
  can update an AppImage in place, downloading only what changed. Takes effect from the first release built with it.

### Changed

- **No repeated "new content" notices with everything unlocked.** The result screen used to announce, after the level up,
  "You have acquired a new character / SS pattern ..." and "3.2 Trax / 4.2T unlocked" even though the unlock options had made
  all of it available from the start (the game decides "new" from the player's level and the rows of its unlock table, not
  from the unlock bits). With the unlock on those windows are not opened; the special-mission notice stays
  (missions are not part of the unlock). With `EMOTIONALSENSE_UNLOCK=0` the game's notices
  appear as before (`EMOTIONALSENSE_UNLOCK_ITEMS=0` keeps the item notices). The "You have acquired a new HD / SS pattern"
  window of the first play of a chart is skipped too (the unlock already had the pattern). The special-mission notice stays: the
  game raises it only for a mission that song just unlocked, so it is not shown once every mission is unlocked. `SD.BIN` is written exactly as before
  (`docs/unlock-table.md`).
- The 2T triggers in `stick` mode no longer depend on the song player's flag, only on the gameplay scene and the style byte.
- The title screen's exit dialog looks like the game's own boxes: an opaque black panel with a thin gold outline, the question in
  white with wide spacing, YES / NO in condensed bold capitals with the chosen one on an orange bar, nothing dimmed and no button hints
  (drawn by code at any internal scale and on the software renderer; the texts are rasterised by `scripts/gen_exit_text.py`).
- The launcher's option hint area shows three lines.

## [0.1.0] - 2026-11-19

First release. DJMAX Portable 3 (`ULKS46236`) boots, plays and saves from your own
ISO, on Linux and Windows, x86-64 and arm64.

### Added

- **Launcher** (Tk window with an original theme, keyboard and gamepad driven, five
  languages: Portuguese of Brazil, English, Spanish, Japanese, Korean). It extracts the
  ISO, decrypts `EBOOT.BIN`, recompiles the game's code to C and compiles it with the
  compiler that travels in its kit (zig on Linux, llvm-mingw on Windows): no CMake, git,
  system compiler or network needed. Command line for scripts (`--iso --prepare`, `--run`,
  `--backup-save`, `--selftest`, `--update`, `--migrate-legacy`).
- **CHD images**: the launcher reads CHD files (`chdman createdvd` or `createcd`, any
  compression) in place of the ISO, with libchdr (BSD-3-Clause) loaded from the kit; the
  file is only read, never converted to a temporary ISO, and the check against the known
  dump is made on the decoded data. `--iso` accepts `.chd`.
- **Quiet by default**: the launcher and the game print nothing to the terminal unless a
  fatal error stops them; `--verbose` (launcher, passed to the game), `--verbose` or
  `EMOTIONALSENSE_LOG=1` (game) and any `EMOTIONALSENSE_TRACE_*` turn the log on. The crash
  report still carries the last log lines. Other libraries' output is untouched.
- **Six packages** (`EmotionalSense-P3-<version>-{windows-x86_64.zip, windows-arm64.zip,
  linux-x86_64.AppImage, linux-x86_64.tar.gz, linux-aarch64.AppImage,
  linux-aarch64.tar.gz}` + `SHA256SUMS`), built natively by `release.yml`;
  `scripts/release_guard.py` fails the release if any artefact holds something derived
  from the game.
- **Portable layout**: everything the launcher and the game write lives in
  `EmotionalSense-P3-data` next to the program (next to the `.AppImage` file, not inside
  it); nothing in the home folder, `%APPDATA%`, `%LOCALAPPDATA%` or the XDG folders. A
  folder that cannot be written to is reported in five languages instead of falling back
  silently; data of earlier development versions is offered for copying, never moved.
- **Crash and hang reports** (`<data>/crashes/crash-<date>-<time>.txt`, plus a minidump on
  Windows): version, system, graphics card, options, guest registers and call stack, the
  last firmware calls and log lines, a native backtrace with the build-id. The launcher
  offers to open the folder, copy the report or open a prefilled GitHub issue
  (`.github/ISSUE_TEMPLATE/crash.yml`); nothing is sent automatically.
- **Fever mode** Respect (default) or Original (`EMOTIONALSENSE_FEVER`, `--fever`).
- **Scoring system** Respect (default, 0 to 1,000,000 from the judgment percentage) or
  Original; display only, both records are kept (`EMOTIONALSENSE_SCORE`, `--score`).
- **Alt+Enter** borderless full screen, "Start in" and "Full screen rate" options;
  **quit from the title** with a confirmation.
- **Confirm button** circle or cross (automatic by language), applied to menus only.
- Optional **data update 1.02** (`--update`, options row); the update's own patcher is never run.
- Internal resolution up to 4x with sub-pixel lane positions; background-video smoothing;
  texture packs; unlock of every song, item and the 4.2T / 6.2T modes (`docs/unlock-table.md`).
- Diagnostics: scene-relative input scripts, polling and poking through pointer paths,
  traces for clock, audio, MPEG, UMD (`docs/diagnostics.md`).
- **CSO images** (CISO v1/v2, as made by PPSSPP/maxcso/ciso) are read by sector like CHD, with no
  temporary ISO (`launcher/es_cso.py`; byte-for-byte test against the ISO). ZSO (LZ4) is recognised
  and refused with a clear message in five languages.
- **Already extracted data is reused**: a data folder that holds the extracted disc is not asked
  for an image again (a new launcher version only redoes the steps after the extraction), and an
  extracted game folder (`PSP_GAME` of ULKS46236) next to the program is offered as the source: it is
  checked and copied, never moved or changed. Incomplete or wrong folders are refused with the reason.
- `--sync-log` / `EMOTIONALSENSE_SYNC_LOG=1`: write the clock, vblank and audio traces to
  `<data>/logs/sync-<time>.log` for a timing report (see `docs/diagnostics.md`).

### Changed

- The guest runs on a monotonic clock at the PSP's native 59.94 Hz; one audio device with
  per-channel rings and a single prefill target; the window presents a completed frame
  instead of reading VRAM while the guest writes it.
- Executables carry the application name: the launcher is `EmotionalSense-P3` and the game
  it starts is `EmotionalSense-P3-game`.

### Fixed

- **Steam Deck (Game Mode) crash of the AppImage**: the launcher started the game and every other
  program with PyInstaller's `_internal` folder first in `LD_LIBRARY_PATH`, so the build machine's
  libstdc++, libz, libzstd, libexpat... shadowed the system's inside the game; a graphics driver
  that then failed to initialise made the Gamescope WSI layer assert and abort the process. Every
  program the launcher starts now gets the environment the system gave the launcher
  (`launcher/es_env.py`, covered by a test).
- Launcher menus react at once: a key or pad press redraws within one 60 Hz frame (the frame goes
  to Tk as raw PPM, about 6x cheaper than PNG+base64; no timer wait), the pad is polled at 120 Hz
  and holds repeat like console menus (350 ms, then about 13 a second, one step per poll).
- The song unlock used to write 1500 contiguous bytes at the wrong address every frame,
  which corrupted the music-select list and hung the game.
- A `jal` is no longer split from its delay slot when a `lui`+`addiu` constant happens to
  point at that slot; this had kept the track, the notes and the HUD off screen.
- The raw `umd0:` sector device the disc check reads is emulated, so the anti-copy check
  passes without touching the ISO.
- The game never leaves an explicit `--data` folder for another one.
- The game is recognised as soon as the file dialog returns (the screen was only redrawn after the
  next key or pad press).
- **Vulkan start-up is now visible and no longer exposed to Steam's layers/runtime** (Steam Deck):
  the game writes `<data>/logs/renderer.log` on every start (which renderer, the relevant
  environment, each Vulkan step with its `VkResult`); when Vulkan does not start the launcher
  shows a dialog (five languages) with the report and an issue link; `--renderer vulkan` is strict
  (exit code 3, no silent software fallback). The offscreen Vulkan instance turns the implicit
  layers off (a failing driver made the Gamescope WSI layer abort the process: reproduced with a
  failing test driver), and the game no longer inherits Steam's runtime folders in
  `LD_LIBRARY_PATH` or its overlay in `LD_PRELOAD`.
- **Launcher on Windows (Proton): the menu scrolled by itself.** A gamepad input that is already
  "pressed" when the controller is first seen (a second, phantom device, a raw HID node) is now
  ignored until it has been released once, directions are tracked per device with a hysteresis
  on the stick, the controller list is no longer closed and reopened every second when a raw
  joystick that is not a game controller is present, and the pad is mute while a system dialog
  (file picker, crash dialog) is open and until what is held is released afterwards.
- **Launcher: every screen is as fluid as the options screen.** The panel gradient was drawn
  pixel by pixel in Python on every frame (60 to 120 ms for the setup, play and loading screens)
  and is now built per row and cached; a screen change shows its first frame inside one 60 Hz
  period; transitions are paced at 60 Hz (they ran at about 30); the loading screen follows the
  worker thread at 8 ms.
- **Linux: the guest's time base was the system clock (`CLOCK_REALTIME`).** Guest time, frame
  pacing and the audio grid now use `CLOCK_MONOTONIC`, like the performance counter on Windows,
  so a time-sync step or a resume cannot move the game's timeline against the music.

### Save compatibility

- The unlock is written into the song table, which is part of `SD.BIN`: a save written
  with the unlock on carries the unlocked charts to any later version and to the PSP. The
  launcher's "Back up save" button keeps a copy first. Respect scores are kept apart, in
  `es_scores.json`.

### Known limitations

- The Windows packages were validated under Wine and by CI, not yet on real hardware; the
  arm64 packages were built, not run on arm64 hardware.
- The Vulkan backend needs a driver that exposes `vulkan-1.dll` (Windows) or
  `libvulkan.so.1` (Linux); it falls back to software rendering when it cannot start.
