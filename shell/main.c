/* EmotionalSense-P3 shell (round 66, Linux): one window for the whole session. It takes the game's own command line (so the launcher, the
 * routes and the tests call it as they called the game), makes the SDL window, and loads the game, which is a library
 * (libEmotionalSense-P3-game.so, game/shell_api.h). When the game asks for a restart (the options dialog's "Restart the game",
 * exit code 76) the library is unloaded and loaded again in the same window and process: the new run starts from nothing and reads the
 * options the dialog changed from launcher.json. Any other code ends the process with that code.
 *
 *   EmotionalSense-P3-game [game arguments] [--stats] [--restarts N]
 *
 * --stats prints, per run, what the process looks like (rss, threads, fds, whether the library is still mapped) and the phase times.
 * --restarts N is a test: the first N times the game restarts are taken as usual, and the run after the Nth gets no EMOTIONALSENSE_SCRIPT and
 * `--frames 120`, so it ends by itself. ES_SHELL_RESTART=0 hands the code 76 back to the caller instead of restarting. */
#include "shell_api.h"

#include <SDL.h>
#include <dirent.h>
#include <dlfcn.h>
#include <limits.h>
#include <malloc.h>
#include <mcheck.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

#define RESTART_CODE 76

static double now_s(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (double)ts.tv_sec + ts.tv_nsec / 1e9;
}

static long rss_kb(void) {
    long pages = 0, res = 0;
    FILE *f = fopen("/proc/self/statm", "r");
    if (f) { if (fscanf(f, "%ld %ld", &pages, &res) != 2) res = 0; fclose(f); }
    return res * (sysconf(_SC_PAGESIZE) / 1024);
}

static int count_dir(const char *path) {
    int n = 0;
    DIR *d = opendir(path);
    if (!d) return -1;
    for (struct dirent *e; (e = readdir(d));) if (e->d_name[0] != '.') n++;
    closedir(d);
    return n - 1 < 0 ? 0 : n;   /* the fd of this very listing is one of them */
}

/* The mappings of the process (a leak of anonymous mmaps shows here when malloc's own numbers do not move). */
static int count_maps(void) {
    int n = 0;
    char ln[2048];
    FILE *f = fopen("/proc/self/maps", "r");
    if (!f) return -1;
    while (fgets(ln, sizeof ln, f)) n++;
    fclose(f);
    return n;
}

/* RssAnon and RssFile (kB) of /proc/self/status: what grows between runs is told apart here. */
static void rss_split(long *anon, long *file) {
    char ln[256];
    *anon = *file = -1;
    FILE *f = fopen("/proc/self/status", "r");
    if (!f) return;
    while (fgets(ln, sizeof ln, f)) { sscanf(ln, "RssAnon: %ld", anon); sscanf(ln, "RssFile: %ld", file); }
    fclose(f);
}

/* Is the library still mapped in this process (the proof dlclose really unloaded it)? */
static int still_mapped(const char *lib) {
    char real[PATH_MAX], ln[2048];
    if (!realpath(lib, real)) return -1;
    int n = 0;
    FILE *f = fopen("/proc/self/maps", "r");
    if (!f) return -1;
    while (fgets(ln, sizeof ln, f)) if (strstr(ln, real)) n++;
    fclose(f);
    return n;
}

int main(int argc, char **argv) {
    int stats = getenv("ES_SHELL_STATS") != NULL, restarts_test = -1, scale = 0, no_window = 0, plain = 0;
    const char *renderer = getenv("EMOTIONALSENSE_RENDERER");
    char *av[256];
    int ac = 0;
    av[ac++] = argv[0];
    for (int i = 1; i < argc && ac < 250; i++) {
        if (!strcmp(argv[i], "--stats")) { stats = 1; continue; }
        if (!strcmp(argv[i], "--restarts") && i + 1 < argc) { restarts_test = atoi(argv[++i]); continue; }
        if (!strcmp(argv[i], "--scale") && i + 1 < argc) scale = atoi(argv[i + 1]);
        else if (!strcmp(argv[i], "--renderer") && i + 1 < argc) renderer = argv[i + 1];
        else if (!strcmp(argv[i], "--version") || !strcmp(argv[i], "-V") || !strcmp(argv[i], "--help") || !strcmp(argv[i], "-h") ||
                 !strcmp(argv[i], "--compress-textures")) no_window = 1;   /* the game answers these without a window */
        av[ac++] = argv[i];
    }
    plain = renderer && *renderer && strcmp(renderer, "vulkan") && strcmp(renderer, "auto");   /* null, software: no Vulkan window */
    const int restart_ok = !getenv("ES_SHELL_RESTART") || strcmp(getenv("ES_SHELL_RESTART"), "0");

    char lib[PATH_MAX + 64];
    ssize_t n = readlink("/proc/self/exe", lib, PATH_MAX);
    if (n <= 0) { fprintf(stderr, "shell: cannot find its own folder\n"); return 1; }
    lib[n] = 0;
    char *slash = strrchr(lib, '/');
    snprintf(slash ? slash + 1 : lib, 64, "libEmotionalSense-P3-game.so");

    /* Each run starts threads; glibc gives new ones arenas that keep what they freed (+2-5 MB of rss per restart, measured). A few arenas are all the game needs. */
    mallopt(M_ARENA_MAX, 4);
    if (getenv("MALLOC_TRACE")) mtrace();   /* with LD_PRELOAD=libc_malloc_debug.so.0: a leak hunt */
    SDL_Window *win = NULL;
    if (!no_window) {
        if (SDL_Init(SDL_INIT_VIDEO) != 0) { fprintf(stderr, "shell: SDL_Init: %s\n", SDL_GetError()); return 1; }
        if (scale <= 0) {   /* the window's own rule (psprecomp window.c): about 70 % of the usable height, whole multiples of the frame */
            SDL_Rect usable;
            scale = SDL_GetDisplayUsableBounds(0, &usable) == 0 ? usable.h * 7 / 10 / 272 : 2;
            if (scale < 1) scale = 1;
        }
        const Uint32 fl = SDL_WINDOW_RESIZABLE | SDL_WINDOW_ALLOW_HIGHDPI;
        win = plain ? NULL : SDL_CreateWindow("EmotionalSense-P3", SDL_WINDOWPOS_CENTERED, SDL_WINDOWPOS_CENTERED, 480 * scale, 272 * scale, fl | SDL_WINDOW_VULKAN);
        if (!win) win = SDL_CreateWindow("EmotionalSense-P3", SDL_WINDOWPOS_CENTERED, SDL_WINDOWPOS_CENTERED, 480 * scale, 272 * scale, fl);
        if (!win) { fprintf(stderr, "shell: window: %s\n", SDL_GetError()); return 1; }
    }
    if (stats) printf("shell: pid %d, baseline rss %ld kB, threads %d, fds %d\n", getpid(), rss_kb(), count_dir("/proc/self/task"), count_dir("/proc/self/fd"));

    const char *script = getenv("EMOTIONALSENSE_SCRIPT") ? strdup(getenv("EMOTIONALSENSE_SCRIPT")) : NULL;
    int rc = 0, restarts = 0, fails = 0;
    for (int run = 0;; run++) {
        const int last = restarts_test >= 0 && restarts >= restarts_test;   /* the test's final run ends by itself */
        if (last) { unsetenv("EMOTIONALSENSE_SCRIPT"); av[ac] = "--frames"; av[ac + 1] = "120"; av[ac + 2] = NULL; }
        else { if (script) setenv("EMOTIONALSENSE_SCRIPT", script, 1); av[ac] = NULL; }
        const double t0 = now_s();
        void *h = dlopen(lib, RTLD_NOW | RTLD_LOCAL);
        es_game_run_fn fn = h ? (es_game_run_fn)dlsym(h, "es_game_run") : NULL;
        if (!fn) { fprintf(stderr, "shell: %s: %s\n", lib, dlerror()); return 1; }
        const double t_open = now_s();
        es_shell_api api = { .window = win, .can_restart = restart_ok, .restarted = run > 0 };
        rc = fn(&api, ac + (last ? 2 : 0), av);
        const double t_ret = now_s();
        dlclose(h);
        malloc_trim(0);   /* give back what the game's threads freed in their arenas (the next run starts from nothing) */
        const double t_close = now_s();
        const int mapped = still_mapped(lib);
        const int bad = mapped != 0;
        if (bad) fails++;
        if (getenv("ES_SHELL_SMAPS")) {   /* the mappings holding more than 1 MB of resident memory: what grows between runs */
            FILE *sm = fopen("/proc/self/smaps", "r");
            char ln[512], hdr[512] = "";
            while (sm && fgets(ln, sizeof ln, sm)) {
                long kb;
                unsigned long lo, hi;
                if (sscanf(ln, "%lx-%lx ", &lo, &hi) == 2) snprintf(hdr, sizeof hdr, "%s", ln);
                else if (sscanf(ln, "Rss: %ld", &kb) == 1 && kb > 200) printf("  smaps %ld kB %s", kb, hdr);
            }
            if (sm) fclose(sm);
        }
        long ranon, rfile;
        rss_split(&ranon, &rfile);
        if (stats)
            printf("run %2d pid %d rc=%d | open %.0f ms, stop->back %.0f ms, dlclose %.0f ms | rss %ld kB (anon %ld, file %ld; malloc in use %d kB, mmapped %d kB) threads %d fds %d maps %d mapped %d %s\n", run + 1, getpid(), rc,
                   (t_open - t0) * 1e3, api.stop_s ? (t_ret - api.stop_s) * 1e3 : -1.0, (t_close - t_ret) * 1e3, rss_kb(), ranon, rfile, mallinfo().uordblks / 1024, mallinfo().hblkhd / 1024,
                   count_dir("/proc/self/task"), count_dir("/proc/self/fd"), count_maps(), mapped, bad ? "FAIL" : "ok");
        fflush(stdout);
        if (rc != RESTART_CODE || !restart_ok) break;
        restarts++;
        SDL_PumpEvents();
        if (SDL_PeepEvents(&(SDL_Event){0}, 1, SDL_GETEVENT, SDL_QUIT, SDL_QUIT) > 0) { rc = 0; break; }   /* the window was closed meanwhile */
    }
    if (win) SDL_DestroyWindow(win);
    if (!no_window) SDL_Quit();
    if (stats) printf("shell: %d restart(s), %d failed run(s)\n", restarts, fails);
    return rc ? rc : fails ? 1 : 0;
}
