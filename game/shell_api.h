/* The contract between the shell (shell/main.c) and the game built as a library (ES_SHELL_LIB, Linux): the shell owns the SDL window and
 * the process; the game, with the whole runtime inside, is loaded, run and unloaded each time it is (re)started. */
#pragma once

typedef struct {
    void *window;        /* in: SDL_Window* the shell made (SDL_WINDOW_VULKAN when the renderer is Vulkan); NULL: the game makes its own */
    int   can_restart;   /* in: 1 when the shell reloads the game on the exit code 76 (the options menu then asks "Restart to apply the changes?") */
    int   restarted;     /* in: 1 when this run is a restart in the same window: the options the in-game menu can change are read from launcher.json */
    double start_s;      /* out: CLOCK_MONOTONIC seconds when es_game_run started */
    double stop_s;       /* out: ... when the game decided to end (the shutdown starts) */
} es_shell_api;

/* es_game_run returns the process exit code of the game (0, ES_EXIT_OPEN_LAUNCHER 75, ES_EXIT_RESTART 76, or an error). */
typedef int (*es_game_run_fn)(es_shell_api *shell, int argc, char **argv);
