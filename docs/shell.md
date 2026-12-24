# The shell: one window, "Restart the game" without closing it (round 66, Linux)

On Linux the game is a **library** (`libEmotionalSense-P3-game.so`: the recompiled game with the runtime inside) and the program called
`EmotionalSense-P3-game` is a small **shell** (`shell/main.c`). The shell takes the same command line the game always took, makes the SDL
window (`SDL_WINDOW_VULKAN` unless the renderer is `null` or `software`), loads the library with `dlopen` and calls
`es_game_run(api, argc, argv)` (`game/shell_api.h`), which does what `main` did and **returns the exit code** instead of ending the process.

- The game ends with **76** (the options menu's "Restart the game"): the shell unloads the library (`dlclose`), loads it again in the same
  process and the same window. Every `static` of the game and of the runtime starts from nothing, as in a new process.
- Any other code ends the shell with that code: 0 (quit), 75 ("Open the launcher"), an error. Closing the window ends the game (code 0).
- `ES_SHELL_RESTART=0` hands the 76 back to the caller instead of restarting (the route of `check_restart` reads the code).
- `--version`, `--help` and `--compress-textures` (the texture pack conversion) do not open a window.

Nothing else changes for the player: the launcher runs `<data>/game/EmotionalSense-P3-game` as before, with the same arguments and environment.
Windows and Android are as they were (the executable and `libemotionalsense_game.so`).

## Options changed in the menu apply to the restarted game

The first run takes its options as always (command line, then environment; `launcher.json` only fills what the menu shows). The shell does not
re-send anything on a restart, and the host (`game/host.c` `restart_options`, only when `es_shell_api.restarted` is 1) reads `launcher.json` for
every option the menu can change, **over** the command line and the environment the process was started with: `fever`, `score`, `speed`,
`button_style`, `triggers_2t`, `keymap`, `confirm`, `start_mode`, `renderer`, `scale`, `present_filter`, `aa`, `high_fps`, `high_fps_effects`, `exact_notes`,
`vrr`, `tex_upscale`, `unlock`, `unlock_items`, `bga_smooth`, `key_trim`, `refresh`, `language` and the AI pack (`texpack`, `texture_pack`:
`EMOTIONALSENSE_TEX_PACK`/`TEX_QUEUE` as `es_texpack.pack_env` sets them). Not re-read: `texpack_auto` (the launcher's background upscaler
decides it while the game runs), `app_update_check`, the launcher-only keys. `confirm` "auto" is the host's own auto (system language), not the
launcher's.

## Closing the menu asks to restart

See `docs/options-dialog.md`: with restart-only options changed, closing the menu asks "Restart to apply the changes?" (RESTART, or CANCEL, the default, which puts the old values back in `launcher.json`). `es_shell_api.can_restart` (the shell's `ES_SHELL_RESTART`) says whether the shell will restart.

## What the shell needed from the runtime

The fork's shell mode (`psp_runtime_shutdown`, `psp_window_adopt`, `psp_window_stop`, the Vulkan teardown, audio, memory and file tables; the
same ones the EmotionalSense-Metro shell uses) plus, for this round: an adopted window gets the host's start mode, title and icon
(`window.c`), and the present thread frees its 32 MB scratch frame, the overlay layer and the check copy when the window ends (each run left
them behind). In `game/`: `crash.c` `es_crash_shutdown` (watchdog thread joined, the log tee's threads joined and the fds given back,
signal handlers, `sigaltstack` and hooks removed), `hle_djmax.c` `es_hle_shutdown` (FFmpeg decoders and the video/audio queues), and the host
ending through `psp_runtime_shutdown` instead of `_Exit`.

## Build

- CMake (`ES_SHELL_LIB`, ON by default on Linux): `libEmotionalSense-P3-game.so` and the shell `EmotionalSense-P3-game` in `build/game/`.
  `-DES_SHELL_LIB=OFF` builds the plain executable (Windows cross builds and Android never use it).
- Kit (`target.json` `game_lib`, Linux only): the runtime and the game are compiled with `-fPIC -DES_SHELL_LIB=1`, linked `-shared
  -Wl,-Bsymbolic` into `game_lib`, and `shell/main.c` is one more compile and link (SDL2 and `-ldl`) as the executable. **One compile of the
  game**, no executable and library twice. A game folder prepared with an older kit (executable only) is prepared again (the stamp has `game_lib`).
- `release_guard`: `libEmotionalSense-P3-game.so` is forbidden in a package like the executable.

## Tests

- `scripts/check_scripts.sh` runs every route through the shell (the same file name, the same arguments); `check_shell_restart` is the route of
  this round: SELECT, two RIGHT on the first row, DOWN and RIGHT on the second, then "Restart the game" and YES, with `--restarts 2`, and checks
  the same pid, the exit codes 76, 76, 0, the library unmapped after each `dlclose` (`mapped 0`) and, in each run's start log, the picture filter the
  run before saved (`launcher.json`), not the one on the command line.
- Test flags of the shell: `--stats` (per run: pid, the phases, rss split anon/file, malloc, threads, fds, mappings, library mapped) and
  `--restarts N` (the first N restarts as usual, then a last run with no script that ends after 120 vblanks). `MALLOC_TRACE=<file>` with
  `LD_PRELOAD=libc_malloc_debug.so.0` is a leak hunt (`mtrace`).

## Measures (Linux x86-64, RTX 3060)

- **Compile of the game** with the kit (zig, 16 jobs, fresh cache, 91 generated files + the runtime): executable 24.0 / 24.2 s, library + shell 24.4 / 24.3 s (+0.4 to +1.2 %).
- **10 restarts** (`--stats --restarts 10`, null renderer, dummy audio, route of `check_shell_restart row`): one pid; threads 1, fds 6, mappings 246 on every run, the library unmapped after each `dlclose`;
  rss after each run 15.4, 16.4, 15.9, 16.3, 16.4, 18.6, 16.5, 16.9, 16.9, 17.3 MB (last run 17.3); stop -> back 24 to 33 ms, `dlopen` 5 ms, `dlclose` 1 ms. malloc in use grows about 0.2 MB a run
  (0.57 -> 2.4 MB): a small leak left in the game or the runtime, not found. Without `mallopt(M_ARENA_MAX, 4)` rss climbed 16 -> 43 MB in 10 runs (glibc arenas of each run's new threads keep what they freed).
- Real Vulkan window (`--scale 1`, RTX 3060, `--restarts 1`): same pid and window, stop -> back 72 and 74 ms, fds 44 -> 46 and mappings 729 -> 744 between the two runs (10 runs on Vulkan not measured).
- Closing the game mid-song (`--frames` at 1000..1400 of `gameplay_fast.script`, which ends in the loading and in the song): back in 24 to 33 ms (the threadman fix d6cc8d0 is in).
