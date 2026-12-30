/* emotionalsense -- leave the game from the title screen, with a confirmation.
 *
 * The cancel button (the game's cross in a menu, which is the host's circle in
 * cross-confirm mode; or Escape) pressed on the TITLE asks "Quit the game?".
 * Yes closes the game cleanly (exit code 0, so the launcher that is waiting for
 * it comes back to the front); No, cancel again or Escape closes the dialog and
 * the title is as it was.
 *
 * The title is told by the scene machine (pointer at 0xC8B30, as host.c): scene
 * 1 with the scene object's class 0xCAB7C and its sub-state word (+0x10) at 1.
 * The same class draws the menus after START (sub-state 3); cancel there goes
 * back to the title by itself, which is not touched. No heap address is used.
 *
 * The dialog is drawn by the host over the presented frame (psprecomp's
 * overlay), with texts rasterised in exit_text.c and shapes drawn here: nothing
 * of the game's art, nothing read from the game. While it is open the game reads
 * no buttons at all. */

#include "edition.h"
#include <psprecomp/render.h>
#include <psprecomp/hle.h>
#include <psprecomp/mem.h>
#include <psprecomp/window.h>

#include <math.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "av_offset.h"
#include "calib.h"
#include <SDL_stdinc.h>
#include "exit_text.h"
#include "lane.h"
#include "opt_json.h"
#include "opt_text.h"
#include "sdbin.h"
#include "button_style.h"
bs_look djmax_button_for_action(int confirm);   /* buttons.c */
#include "speed_glyphs.h"
#include "version.h"
#include "psprecomp/log.h"

#define PAD_SELECT 0x0001u
#define PAD_START  0x0008u
#define PAD_UP     0x0010u
#define PAD_RIGHT  0x0020u
#define PAD_DOWN   0x0040u
#define PAD_LEFT   0x0080u
#define PAD_LT     0x0100u
#define PAD_RT     0x0200u
/* The filter sees the pad as the game does (after the face swap): its menu "OK" and "Cancel" are the buttons the edition
 * confirms and cancels with (circle and cross in KR, the other way round in the US builds: ES_NATIVE_CONFIRM_CROSS). */
#define PAD_CONFIRM (ES_NATIVE_CONFIRM_CROSS ? 0x4000u : 0x2000u)
#define PAD_CANCEL  (ES_NATIVE_CONFIRM_CROSS ? 0x2000u : 0x4000u)

#define SCENE_PTR     ES_APP_PTR
#define TITLE_SCENE   1u
#define TITLE_CLASS   ES_TITLE_CLASS
#define TITLE_SUBSTATE 0x10u    /* 1 title, 3 menus */
#define ARM_FRAMES    20        /* title steady for this many reads before a press counts */

static atomic_int g_open;       /* dialog visible */
static atomic_int g_sel;        /* 0 yes, 1 no */
static int g_lang;
static int g_confirm_cross;     /* confirm with cross (the keys of the dialog do not depend on it) */
static int g_enabled = 1;
static atomic_int g_on_title;   /* the title is on screen (set by the pad filter, read by the overlay) */

void es_exit_set_confirm_cross(int cross) { g_confirm_cross = cross != 0; }
void es_exit_enable(int on) { g_enabled = on; }

#ifdef _WIN32
#include <windows.h>
/* Wine/Proton: ntdll exports wine_get_version (real Windows does not). */
static int under_wine(void) {
    HMODULE n = GetModuleHandleA("ntdll.dll");
    return n && GetProcAddress(n, "wine_get_version") != NULL;
}
#endif

/* Steam Game Mode (gamescope) keeps LANG at the system default; the language the
 * user chose is the Steam client's, in ~/.steam/registry.vdf ("language"). Same
 * order as launcher/es_i18n.py. Returns a language index or -1. */
static const char *henv(const char *n) {      /* Wine also exposes the host's as WINE_HOST_<n> */
    const char *v = getenv(n);
    if (v && *v) return v;
#ifdef _WIN32
    char b[96];
    snprintf(b, sizeof b, "WINE_HOST_%s", n);
    v = getenv(b);
    if (v && *v) return v;
#endif
    return NULL;
}

static int steam_lang(void) {
    const char *pre = "";
#ifdef _WIN32
    if (!under_wine()) return -1;      /* real Windows: nothing changes */
    pre = "Z:";                        /* the Unix HOME seen from Wine */
#endif
    const char *e = henv("SteamGameLanguage");
    if (e && *e) {
        if (!strncmp(e, "brazilian", 9) || !strncmp(e, "portuguese", 10)) return 1;
        if (!strncmp(e, "spanish", 7) || !strncmp(e, "latam", 5)) return 2;
        if (!strncmp(e, "japanese", 8)) return 3;
        if (!strncmp(e, "koreana", 7)) return 4;
        if (!strncmp(e, "english", 7)) return 0;
    }
    static const char *const sv[] = { "SteamDeck", "SteamGamepadUI", "SteamOS", "GAMESCOPE_WAYLAND_DISPLAY",
                                      "SteamAppId", "SteamGameId", "STEAM_COMPAT_DATA_PATH" };
    int sess = 0;
    for (int i = 0; i < 7 && !sess; i++) sess = henv(sv[i]) != NULL;
    const char *xd = henv("XDG_CURRENT_DESKTOP");
    if (!sess && !(xd && strstr(xd, "gamescope"))) return -1;
    const char *h = henv("HOME");
    if (!h || !*h) return -1;
    static const char *const rel[] = { "/.steam/registry.vdf", "/.local/share/Steam/registry.vdf" };
    for (int r = 0; r < 2; r++) {
        char path[1024];
        snprintf(path, sizeof path, "%s%s%s", pre, h, rel[r]);
        FILE *f = fopen(path, "r");
        if (!f) continue;
        char line[512];
        int res = -1;
        while (fgets(line, sizeof line, f)) {
            char *k = strstr(line, "\"language\"");
            if (!k) continue;
            char *q = strchr(k + 10, '"');
            if (!q) continue;
            q++;
            if (!strncmp(q, "brazilian", 9) || !strncmp(q, "portuguese", 10)) res = 1;
            else if (!strncmp(q, "spanish", 7) || !strncmp(q, "latam", 5)) res = 2;
            else if (!strncmp(q, "japanese", 8)) res = 3;
            else if (!strncmp(q, "koreana", 7)) res = 4;
            else if (!strncmp(q, "english", 7)) res = 0;
            break;
        }
        fclose(f);
        if (res >= 0) return res;
    }
    return -1;
}

static int pick_lang_from(int use_env) {
    const char *v = use_env ? getenv("EMOTIONALSENSE_LANG") : NULL;
    if (!v || !*v || !strcmp(v, "auto")) {
        { int sl = steam_lang(); if (sl >= 0) return sl; }
        static const char *const names[] = { "LC_ALL", "LC_MESSAGES", "LANG" };
        v = NULL;
        for (int i = 0; i < 3 && !v; i++) {
            const char *e = getenv(names[i]);
            if (e && *e && strcmp(e, "C") && strcmp(e, "POSIX")) v = e;
        }
#ifdef _WIN32
        extern int es_windows_ui_lang(void);   /* host.c */
        if (!v) { int l = es_windows_ui_lang(); return l >= 0 ? l : 0; }
#endif
        if (!v) return 0;
    }
    if (!strncmp(v, "pt", 2)) return 1;
    if (!strncmp(v, "es", 2)) return 2;
    if (!strncmp(v, "ja", 2)) return 3;
    if (!strncmp(v, "ko", 2)) return 4;
    return 0;
}
static int pick_lang(void) { return pick_lang_from(1); }


/* ---- the options screen: it takes the place of the game's own OPTION (START or confirm on that item of the title) ----------------------------------------------------------
 * Rows from es_opt_defs (opt_text.c, generated from the launcher's locales). Up/down pick a row, left/right change its
 * value, the cancel button or Esc go back and close. Each change is written to <root>/launcher.json at once (the launcher
 * sees it) and applied if the option is live; the others show a note that they need a restart. The game reads
 * nothing while it is open, like the exit dialog. */
extern int djmax_button_style;           /* buttons.c: the one live option so far (docs/options-dialog.md) */

static atomic_int g_opt_open;
/* The game's own OPTION runs under the screen (rounds 119 and 120): the press goes through, the game opens its OPTION (its music,
 * its leaving and coming back to the title), black covers all of it, and on closing the game is sent back with its cancel button.
 * Only an edition whose table names the title sub-state of OPTION; the others open the screen without the game's. */
#ifndef ES_TITLE_SUB_OPTION
#define ES_TITLE_SUB_OPTION 0u
#endif
enum { OVER_OFF, OVER_ENTER, OVER_SHOWN, OVER_LEAVE };
static atomic_int g_over;
static atomic_uint g_over_vb;            /* when it entered the state */
static int g_over_calib;                 /* "calibrate" was chosen: it opens once the game is back on the title */
static void over_set(int state) {
    atomic_store(&g_over_vb, (unsigned)psp_display_vblanks());
    atomic_store(&g_over, state);
    psp_log("options: game's OPTION %s at vblank %llu\n", state == OVER_OFF ? "gone" : state == OVER_ENTER ? "asked for" : state == OVER_SHOWN ? "covered" : "leaving",
            (unsigned long long)psp_display_vblanks());
}
static int g_opt_row, g_opt_top;         /* selected row; first visible row (indexes into g_vis) */
static int g_kb;                         /* the list open (below): 1 keyboard, 2 controller */
static int g_launcher_row;               /* two more rows at the end: "Restart the game" and "Open the launcher" (only when a launcher started the game) */
int es_exit_code;                        /* the process exit code the host leaves with (0, or ES_EXIT_OPEN_LAUNCHER) */
#define ES_EXIT_OPEN_LAUNCHER 75         /* = launcher/es_main.py GAME_EXIT_OPEN_LAUNCHER */
#define ES_EXIT_RESTART 76               /* = launcher/es_main.py GAME_EXIT_RESTART */
static int g_restart;                    /* the confirmation box on screen is not the exit one (opened from the options): 1 "Restart the game?", 2 "Restore defaults?", 3 "Restart to apply the changes?", 4 the one-button note of where the options went */
int es_shell_mode;                       /* host.c: the game runs in a shell that restarts it on the exit code 76 */
/* The rows of a category: an option index, or one of these. */
enum { ROW_KB = -1, ROW_PAD = -2, ROW_GEAR = -3, ROW_DIFFICULTY = -4, ROW_SOUND = -5, ROW_AUTOSAVE = -6, ROW_RESTART = -7, ROW_LAUNCHER = -8 };
/* The game's own OPTION values: one byte each at ES_PLAY_MODE_BYTE + 0xC, the first bytes of SD.BIN (same order). The
 * control style (+3) is not offered: which byte it is was not proven. */
#define ORIG_BASE (ES_PLAY_MODE_BYTE + 0xCu)
static const struct orig { int row, off, n, label, help, str[3]; uint8_t val[3]; } k_orig[] = {
    { ROW_GEAR, 1, 3, ES_OPT_GEAR, ES_OPT_HELP_GEAR, { ES_OPT_GEAR_LEFT, ES_OPT_GEAR_CENTER, ES_OPT_GEAR_RIGHT }, { 0, 1, 2 } },
    { ROW_DIFFICULTY, 4, 3, ES_OPT_DIFFICULTY, ES_OPT_HELP_DIFFICULTY, { ES_OPT_EASY, ES_OPT_NORMAL, ES_OPT_HARD }, { 0, 1, 2 } },
    { ROW_SOUND, 2, 2, ES_OPT_SOUND_OUT, ES_OPT_HELP_SOUND, { ES_OPT_EARPHONE, ES_OPT_SPEAKER }, { 0, 1 } },
    { ROW_AUTOSAVE, 6, 2, ES_OPT_AUTOSAVE, ES_OPT_HELP_AUTOSAVE, { -1, -1 }, { 1, 0 } },   /* on / off: the launcher's words */
};
static uint8_t g_orig[ES_SDBIN_N];       /* the game's block, as read when the screen opened and changed since */
static es_sdbin g_sd;
static char g_sd_path[1200];             /* the SD.BIN the game loaded or saved (hle_djmax.c) */
void es_opt_save_path(const char *path) { snprintf(g_sd_path, sizeof g_sd_path, "%s", path); }

/* The categories, in the order of the screen; tab -1 has no launcher options. */
enum { CAT_SCREEN, CAT_RULES, CAT_CONTROLS, CAT_VIDEO, CAT_TEXTURES, CAT_AUDIO, CAT_GENERAL, CAT_EXIT, NCATS };
static const int k_cat_tab[NCATS] = { -1, 4, 3, 0, 2, 1, 5, -1 };
#define MAX_ROWS (ES_OPT_N + 6)
static int g_vis[MAX_ROWS], g_nvis;       /* the rows of the current category */
static int g_cats[NCATS], g_ncats, g_cat; /* the categories this build shows, the current one (index into g_cats) */
static int g_col;                         /* 0 categories, 1 the rows, 2 the values of the row */
static int g_vsel;                        /* the value highlighted in column 2 */
static int g_val[ES_OPT_N];              /* current value index, -1 unknown */
static int g_run[ES_OPT_N], g_run_init;  /* the values this run of the game started with (the first open of the menu) */
static int g_pack;                       /* the AI texture pack is built (<root>/textures/.es-complete), read when the dialog opens */
static int g_pack_msg;                   /* frames left of the "build it in the launcher" note after trying to turn the pack on */
static const char *g_seed[ES_OPT_N];     /* what the host was started with, per option */
static char g_root[1100];                /* where launcher.json is */
#define OPT_ROWS 8

static int opt_nvals(int o) {
    const es_opt_def *d = &es_opt_defs[o];
#ifdef __ANDROID__
    if (d->android_n > 0) return d->android_n;
#endif
    return d->nvals;
}

void es_opt_set_root(const char *root) { snprintf(g_root, sizeof g_root, "%s", root); }

/* The host tells the value an option started with (the argument or variable it got); NULL/"" leaves it unknown. */
void es_opt_seed(const char *key, const char *val) {
    for (int o = 0; o < ES_OPT_N; o++)
        if (!strcmp(es_opt_defs[o].key, key)) g_seed[o] = (val && *val) ? val : NULL;
}

/* a value written outside the dialog and already in use (the calibration): nothing to restart for */
void es_opt_applied(const char *key, int value)
{
    for (int o = 0; o < ES_OPT_N; o++)
        if (!strcmp(es_opt_defs[o].key, key)) g_val[o] = g_run[o] = value;
}

/* the launcher's default: the first value the build offers (the generator keeps it first); on Android the automatic upscale of new textures is off (the app's own default) */
static int opt_hidden(int o, int i);
static int opt_default(int o) {
    int i = 0;
    while (i < opt_nvals(o) - 1 && opt_hidden(o, i)) i++;
    return i;
}

/* values the Android launcher has no such choice for (its lists: renderer vulkan|software, scale auto|1..4) */
static int opt_hidden(int o, int i) {
#ifdef __ANDROID__
    const es_opt_def *d = &es_opt_defs[o];
    return (!strcmp(d->key, "scale") && !strcmp(d->val[i], "native")) || (!strcmp(d->key, "renderer") && !strcmp(d->val[i], "auto"));
#else
    (void)o; (void)i;
    return 0;
#endif
}

/* the rows of category c: the launcher's options of its tab in the launcher's order (the generator gives each option its
 * place in OPTION_TABS; "Keyboard" has one too, "Controller" comes right after it), around them the game's own */
static int cat_rows(int c, int *out) {
    const int t = k_cat_tab[c];
    int n = 0, pos[MAX_ROWS];
    for (int o = -2; t >= 0 && o < ES_OPT_N; o++) {
        if (o >= 0 && !strcmp(es_opt_defs[o].key, "calibrate") && !es_calib_available()) continue;
        const int tab = o < 0 ? ES_OPT_KB_TAB : es_opt_defs[o].tab, p = o < 0 ? 2 * ES_OPT_KB_POS + (o == -2) : 2 * es_opt_defs[o].pos;
        if (tab != t) continue;
#ifdef __ANDROID__
        if (o >= 0 && es_opt_defs[o].android_n < 0) continue;
#endif
        int i = n++;
        for (; i > 0 && pos[i - 1] > p; i--) { out[i] = out[i - 1]; pos[i] = pos[i - 1]; }
        out[i] = o; pos[i] = p;
    }
    const int first = c == CAT_SCREEN ? ROW_GEAR : c == CAT_RULES ? ROW_DIFFICULTY : c == CAT_AUDIO ? ROW_SOUND : c == CAT_GENERAL ? ROW_AUTOSAVE : 0;
    if (first) { memmove(out + 1, out, (size_t)n * sizeof *out); out[0] = first; n++; }
    if (c == CAT_GENERAL) {       /* only when a launcher started the game */
        const char *e = getenv("EMOTIONALSENSE_LAUNCHER_BACK");
        if (e && !strcmp(e, "1")) { out[n++] = ROW_RESTART; out[n++] = ROW_LAUNCHER; }
    }
    return n;
}

static void cat_select(int i) {
    g_cat = i; g_opt_row = 0; g_opt_top = 0;
    g_nvis = cat_rows(g_cats[i], g_vis);
}

static void opt_build(void) {
    { const char *e = getenv("EMOTIONALSENSE_LAUNCHER_BACK"); g_launcher_row = e && !strcmp(e, "1"); }
    int tmp[MAX_ROWS];
    g_ncats = 0;
    for (int c = 0; c < NCATS; c++) if (c == CAT_EXIT || cat_rows(c, tmp)) g_cats[g_ncats++] = c;   /* a category with nothing in this build is not shown */
    cat_select(0);
}

static int opt_find(int o, const char *v) {
    for (int i = 0; i < opt_nvals(o); i++) if (v && !opt_hidden(o, i) && !strcmp(es_opt_defs[o].val[i], v)) return i;
    return -1;
}

/* a numeric row (ES_OPT_K_NUM) keeps the number itself in g_val; str[] is {min, max, step} */
static int opt_num(const es_opt_def *d, const char *v) {
    if (!v || !*v) return 0;
    char *end;
    long n = strtol(v, &end, 10);
    return *end || n < d->str[0] || n > d->str[1] ? 0 : (int)n;
}

static void open_options(void) {
    char buf[64];
    for (int o = 0; o < ES_OPT_N; o++) {
        int i = -1;
        if (es_opt_defs[o].kind == ES_OPT_K_NUM) {
            g_val[o] = opt_num(&es_opt_defs[o], es_json_get(g_root, es_opt_defs[o].key, buf, sizeof buf) ? buf : g_seed[o]);
            continue;
        }
        if (es_json_get(g_root, es_opt_defs[o].key, buf, sizeof buf)) i = opt_find(o, buf);   /* what the player chose last */
        if (i < 0) i = opt_find(o, g_seed[o]);
        g_val[o] = i < 0 ? opt_default(o) : i;     /* not told: the launcher's default (the first value, gen_opt_text.py) */
    }
    if (!g_run_init) { memcpy(g_run, g_val, sizeof g_run); g_run_init = 1; }
    {   char marker[1200];
        snprintf(marker, sizeof marker, "%s/textures/.es-complete", g_root);     /* es_texpack.COMPLETE_MARKER */
        FILE *f = g_root[0] ? fopen(marker, "rb") : NULL;
        g_pack = f != NULL;
        if (f) fclose(f);
        g_pack_msg = 0;
    }
    for (int i = 0; i < ES_SDBIN_N; i++) g_orig[i] = psp_read8(ORIG_BASE + (uint32_t)i);
    es_sdbin_open(&g_sd, g_sd_path, g_orig);
    cat_select(0); g_col = 0; g_kb = 0;
    atomic_store(&g_opt_open, 1);
    psp_log("options: screen opened at vblank %llu\n", (unsigned long long)psp_display_vblanks());
}

/* The keyboard map (round 53) and the controller map: two rows, "Keyboard" and "Controller", each opening a list of actions and
 * "Restore default". OK on an action waits for a key or a button (the window hands it over, nothing reaches the game). */
#define KB_ACTIONS 16
/* the keyboard list's rows: Track 1 to 6 as DJMAX RESPECT numbers them, then the rest (es_keymap.SHOWN; no Down, no SELECT) */
static const int k_kb_order[] = { 2, 0, 3, 6, 7, 5, 4, 8, 9, 10, 12, 13, 14, 15 };
#define KB_SHOWN ((int)(sizeof k_kb_order / sizeof k_kb_order[0]))
#define ROW_ACTION(r) (g_kb == 2 ? (r) : k_kb_order[r])
#define LIST_ACTIONS (g_kb == 2 ? PSP_PAD_ACTIONS : KB_SHOWN)
#define KB_ROWS (LIST_ACTIONS + 1)
static int g_kb, g_kb_row, g_kb_top;     /* the list open; its selected row; its first visible row */
static int g_kb_cap;                     /* waiting for a key or a button */
static int g_kb_msg;                     /* frames left of "That key is reserved" */
static int g_kb_wait;                    /* a capture just ended: ignore the pad until every button is up (the key may still be held) */

/* leaving the screen (for good, or for a box on top of it): the game's own values go to SD.BIN */
static void screen_hide(void) {
    atomic_store(&g_opt_open, 0);
    const int n = es_sdbin_commit(&g_sd, g_sd_path, g_orig);
    if (n) psp_log(n > 0 ? "options: SD.BIN updated (%d byte(s))\n" : "options: SD.BIN is not the file read at opening, not written (%d)\n", n);
}

/* launcher.json keeps one key per action ("kb_cross": "Z", "pad_cross": "A"), the names RecompLauncher writes too. */
/* "kbmap" / "padmap" hold the last resolved maps; a "kb_*" / "pad_*" entry counts only when it differs from them, because
 * RecompLauncher writes just the action the player changed (es_keymap.from_file is the same rule). */
void es_inputmap_load(const char *root, int keys) {
    static char spec[1100], base[KB_ACTIONS][64];
    char k[40], v[64];
    psp_window_set_default_key("stick_left", "Left Shift");      /* the turntable: held = that side's lane, released = the main lane */
    psp_window_set_default_key("stick_right", "Right Shift");
    psp_window_keymap_reset();
    if (keys) {
        if (!es_json_get(root, "kbmap", spec, sizeof spec)) spec[0] = 0;
        psp_window_set_keymap(spec);
        for (int i = 0; i < KB_ACTIONS; i++) psp_window_key_name(psp_window_action_name(i), base[i], sizeof base[i]);
        for (int i = 0; i < KB_ACTIONS; i++) {
            snprintf(k, sizeof k, "kb_%s", psp_window_action_name(i));
            if (es_json_get(root, k, v, sizeof v) && SDL_strcasecmp(*v ? v : "none", base[i]) &&
                psp_window_set_key(psp_window_action_name(i), v) != 0)
                psp_log("emotionalsense: %s = '%s' refused\n", k, v);
        }
    }
    psp_window_padmap_reset();
    if (es_json_get(root, "padmap", spec, sizeof spec))          /* "cross=B,up=Y" */
        for (char *p = spec, *next; p && *p; p = next) {
            next = strchr(p, ',');
            if (next) *next++ = 0;
            char *eq = strchr(p, '=');
            if (eq) { *eq = 0; psp_window_set_pad_button(p, eq + 1); }
        }
    for (int i = 0; i < PSP_PAD_ACTIONS; i++) psp_window_pad_button_name(psp_window_action_name(i), base[i], sizeof base[i]);
    for (int i = 0; i < PSP_PAD_ACTIONS; i++) {
        snprintf(k, sizeof k, "pad_%s", psp_window_action_name(i));
        if (es_json_get(root, k, v, sizeof v) && SDL_strcasecmp(v, base[i]) &&
            psp_window_set_pad_button(psp_window_action_name(i), v) != 0)
            psp_log("emotionalsense: %s = '%s' refused\n", k, v);
    }
}

static int map_write(const char *prefix, const char *action, const char *value) {
    char k[40], v[64];
    snprintf(k, sizeof k, "%s_%s", prefix, action);
    snprintf(v, sizeof v, "%s", strcmp(value, "none") ? value : "");
    if (v[0] >= 'a' && v[0] <= 'z' && !v[1]) v[0] = (char)(v[0] - 32);      /* a letter as RecompLauncher writes it */
    return es_json_set(g_root, k, v);
}

static void kb_save(void) {              /* the map is applied already; launcher.json keeps it for the next start and for the launchers */
    char spec[1100], nm[64];
    if (psp_window_get_keymap(spec, sizeof spec) != 0 || !g_root[0]) return;
    int w = es_json_set(g_root, "kbmap", spec);
    for (int i = 0; i < KB_ACTIONS; i++)
        if (psp_window_key_name(psp_window_action_name(i), nm, sizeof nm) == 0) w |= map_write("kb", psp_window_action_name(i), nm);
    psp_log("options: keymap = '%s' (%s)\n", spec, w == 0 ? "saved" : "not saved");
}

static void pad_save(void) {
    char nm[64], spec[400] = "";
    static const char *const def[PSP_PAD_ACTIONS] = { "D-Pad Up", "D-Pad Down", "D-Pad Left", "D-Pad Right", "A", "B", "X", "Y", "LB", "RB", "Start", "Back" };
    if (!g_root[0]) return;
    int w = 0;
    for (int i = 0; i < PSP_PAD_ACTIONS; i++) {
        const char *a = psp_window_action_name(i);
        if (psp_window_pad_button_name(a, nm, sizeof nm) != 0) continue;
        w |= map_write("pad", a, nm);
        const size_t o = strlen(spec);
        if (strcmp(nm, def[i])) snprintf(spec + o, sizeof spec - o, "%s%s=%s", o ? "," : "", a, nm);
    }
    w |= es_json_set(g_root, "padmap", spec);
    psp_log("options: controller map %s\n", w == 0 ? "saved" : "not saved");
}

static void kb_apply(const char *name) {
    if (g_kb == 2) {
        if (g_kb_row >= PSP_PAD_ACTIONS) psp_window_padmap_reset();
        else if (psp_window_set_pad_button(psp_window_action_name(g_kb_row), name) != 0) return;
        pad_save();
        return;
    }
    if (g_kb_row >= KB_SHOWN) { psp_window_keymap_reset(); kb_save(); return; }
    if (psp_window_set_key(psp_window_action_name(k_kb_order[g_kb_row]), name) == 0) kb_save();
    else g_kb_msg = 150;
}

static void cap_start(void) { g_kb_cap = 600; g_kb_msg = 0; if (g_kb == 2) psp_window_pad_capture(1); else psp_window_capture(1); }
static void cap_end(void) { psp_window_capture(0); psp_window_pad_capture(0); g_kb_cap = 0; g_kb_wait = 1; }

/* writes the value of option o to launcher.json (a boolean as a boolean) and applies it when it is live */
static void opt_set(int o, int i) {
    const es_opt_def *d = &es_opt_defs[o];
    g_val[o] = i;
    int w = -1;
    if (d->kind == ES_OPT_K_NUM) {
        char num[16];
        snprintf(num, sizeof num, "%d", i);
        if (g_root[0]) w = es_json_set_raw(g_root, d->key, num);
        psp_log("options: %s = %s (after a restart, %s)\n", d->key, num, w == 0 ? "saved" : "not saved");
        return;
    }
    if (g_root[0]) w = d->kind == ES_OPT_K_BOOL ? es_json_set_raw(g_root, d->key, d->val[i]) : es_json_set(g_root, d->key, d->val[i]);
    /* a choice made here is the player's: without the mark the launcher would undo an "off" once */
    if (g_root[0] && !strcmp(d->key, "high_fps")) es_json_set_raw(g_root, "high_fps_migrated", "true");
    if (d->live == 1 && !strcmp(d->key, "button_style")) djmax_button_style = i;      /* index = BS_* */
    if (d->live == 1 && !strcmp(d->key, "video_upscale")) psp_render_video_fsr = !i;  /* the first value is "on" */
    if (d->live == 1 && !strcmp(d->key, "keysounds")) es_keysounds_set(d->val[i]);   /* read at each song's chart parse */
    if (d->kind == ES_OPT_K_LANG) g_lang = i == 0 ? pick_lang_from(0) : i - 1;         /* "auto" is the system's; the others are in LANGS order */
    psp_log("options: %s = %s (%s, %s)\n", d->key, d->val[i], d->live == 1 ? "live" : d->live == 2 ? "launcher only" : "after a restart",
            w == 0 ? "saved" : "not saved");
}

/* a restart-only option differs from what the game runs with, and something can restart it (the shell, or the launcher that waits) */
static int restart_pending(void) {
    if (!es_shell_mode && !g_launcher_row) return 0;
    for (int o = 0; o < ES_OPT_N; o++) if (es_opt_defs[o].live == 0 && es_opt_defs[o].kind != ES_OPT_K_ACT && g_val[o] != g_run[o]) return 1;
    return 0;
}

static void restart_undo(void) {
    for (int o = 0; o < ES_OPT_N; o++) if (es_opt_defs[o].live == 0 && es_opt_defs[o].kind != ES_OPT_K_ACT && g_val[o] != g_run[o]) opt_set(o, g_run[o]);
}

static const struct orig *row_orig(int r) {
    for (size_t i = 0; i < sizeof k_orig / sizeof k_orig[0]; i++) if (k_orig[i].row == r) return &k_orig[i];
    return NULL;
}
static int row_is_num(int r) { return r >= 0 && es_opt_defs[r].kind == ES_OPT_K_NUM; }
/* how many values the row's list has; 0: no list (a number, an action, a screen of its own) */
static int row_nvals(int r) {
    const struct orig *g = row_orig(r);
    if (g) return g->n;
    if (r < 0 || es_opt_defs[r].kind == ES_OPT_K_ACT || es_opt_defs[r].kind == ES_OPT_K_NUM) return 0;
    return opt_nvals(r);
}
static int row_hidden(int r, int i) { return r >= 0 && opt_hidden(r, i); }
/* the current value's place in the list, -1 unknown */
static int row_cur(int r) {
    const struct orig *g = row_orig(r);
    if (!g) return r >= 0 ? g_val[r] : -1;
    for (int i = 0; i < g->n; i++) if (g->val[i] == g_orig[g->off]) return i;
    return -1;
}
static int row_label(int r) {
    const struct orig *g = row_orig(r);
    if (g) return g->label;
    return r == ROW_KB ? ES_OPT_KEYBOARD : r == ROW_PAD ? ES_OPT_CONTROLLER : r == ROW_RESTART ? ES_OPT_RESTART
         : r == ROW_LAUNCHER ? ES_OPT_LAUNCHER : es_opt_defs[r].label;
}
/* the string of value i of the row */
static int row_value(int r, int i) {
    const struct orig *g = row_orig(r);
    if (!g) return es_opt_defs[r].str[i];
    if (g->str[i] >= 0) return g->str[i];
    for (int o = 0; o < ES_OPT_N; o++)                  /* on / off, as any boolean row writes them */
        if (es_opt_defs[o].kind == ES_OPT_K_BOOL && !strcmp(es_opt_defs[o].val[0], "true")) return es_opt_defs[o].str[i];
    return ES_OPT_TITLE;
}

static void row_choose(int r, int i) {
    const struct orig *g = row_orig(r);
    if (!g) { if (i != g_val[r]) opt_set(r, i); return; }
    g_orig[g->off] = g->val[i];
    psp_write8(ORIG_BASE + (uint32_t)g->off, g->val[i]);
    psp_log("options: game value +%d = %d\n", g->off, g->val[i]);
}

/* a number: to the next multiple of the step (a calibrated 57 goes to 55, so the arrows can reach 0) */
static void num_change(int o, int dir) {
    const es_opt_def *d = &es_opt_defs[o];
    const int s = d->str[2], b = g_val[o] - (dir < 0);
    int v = b - (b % s + s) % s + (dir > 0 ? s : 0);
    v = v < d->str[0] ? d->str[0] : v > d->str[1] ? d->str[1] : v;
    if (v != g_val[o]) opt_set(o, v);
}

/* "Restore defaults": every option this build shows goes back to the launcher's default (language, like the launcher's own, stays;
 * the AI textures folder, the edition and the update notices are not options of the dialog), the keyboard map too */
static void opt_restore(void) {
    for (int o = 0; o < ES_OPT_N; o++) {
        const es_opt_def *d = &es_opt_defs[o];
        if (d->kind == ES_OPT_K_ACT || d->kind == ES_OPT_K_LANG || (!d->nvals && d->kind != ES_OPT_K_NUM)) continue;
#ifdef __ANDROID__
        if (d->android_n < 0) continue;
#endif
        opt_set(o, d->kind == ES_OPT_K_NUM ? 0 : opt_default(o));
    }
    psp_window_keymap_reset();
    kb_save();
    psp_window_padmap_reset();
    pad_save();
    psp_log("options: defaults restored\n");
}

/* the title scene's sub-state (1 title, 3 menus, ES_TITLE_SUB_OPTION), 0 in any other scene */
static uint32_t title_sub(void) {
    if (psp_scene_now() != TITLE_SCENE) return 0;
    uint32_t app = psp_read32(SCENE_PTR);
    if (app < PSP_RAM_BASE || app >= PSP_RAM_BASE + 0x02000000u) return 0;
    uint32_t obj = psp_read32(app + 0);
    if (obj < PSP_RAM_BASE || obj >= PSP_RAM_BASE + 0x02000000u) return 0;
    return psp_read32(obj) == TITLE_CLASS ? psp_read32(obj + TITLE_SUBSTATE) : 0;
}

/* Is the game showing its title screen? */
static int on_title(void) { return title_sub() == 1; }

/* the title's carousel is on OPTION (0 ARCADE, 1 MISSION, 2 LOUNGE, 3 OPTION); call only when on_title() */
#define TITLE_ITEM        0x14u
#define TITLE_ITEM_OPTION 3u
static int on_option_item(void) { return psp_read32(psp_read32(psp_read32(SCENE_PTR)) + TITLE_ITEM) == TITLE_ITEM_OPTION; }

static uint32_t g_goto_vb;               /* SELECT on the title: the vblank the carousel started to turn to OPTION (0 not turning) */
static int g_goto_open;                  /* ... and open the screen there (the Android options button) */
static int g_moved_seen;                 /* the note below was shown in this run */

static void open_dialog(void) {
    atomic_store(&g_sel, 1);        /* default: No */
    atomic_store(&g_open, 1);
    psp_log("exit: confirmation opened\n");
}

/* once per install (a file, since the launcher drops the keys it does not know from launcher.json): where the options went */
static void moved_note(void) {
    char path[1200];
    snprintf(path, sizeof path, "%s/options_note_seen", g_root);
    FILE *f = g_root[0] ? fopen(path, "r") : NULL;
    if (f) { fclose(f); return; }
    if (g_moved_seen) return;
    g_moved_seen = 1;
    if (g_root[0] && (f = fopen(path, "w")) != NULL) fclose(f);
    g_restart = 4;
    open_dialog();
}

#ifdef __ANDROID__
/* ---- touch (Android, round 62) ----------------------------------------------------------------------------------
 * A tap in the dialogs arrives in 480x272 frame units (host.c, nativeHostDialogTap). It picks the row, value or answer
 * the way the geometry below draws them, then asks for a button press the filter below ORs in for 3 reads: the dialog
 * runs its own keyboard logic on it (confirm, cancel, left/right), nothing else to keep in step. */
static atomic_uint g_synth;              /* buttons to add to the next reads */
static atomic_int g_synth_n;             /* how many reads are left */

static void synth(uint32_t b) { atomic_store(&g_synth, b); atomic_store(&g_synth_n, 3); }

/* 0 none, 1 the yes/no box (exit, restart), 2 the options (or its keyboard list) */
int es_exit_dialog_kind(void) { return atomic_load(&g_opt_open) ? 2 : atomic_load(&g_open) ? 1 : atomic_load(&g_over) ? 2 : 0; }
static atomic_int g_open_opt_req;
int es_exit_on_title(void) { return atomic_load(&g_on_title); }
void es_exit_request_options(void) { atomic_store(&g_open_opt_req, 1); }

void es_exit_touch(float x, float y) {
    if (es_calib_active()) {             /* draw_calib's screens: the intro's two hints, the menu's and the result's rows */
        es_calib_view v;
        es_calib_get_view(&v);
        if (v.state == ES_CAL_INTRO) synth(y > 165.0f && x > 240.0f ? PAD_CANCEL : PAD_CONFIRM);
        else if (v.state == ES_CAL_HUB || v.state == ES_CAL_RESULT) {
            const int row = (int)floorf((y - ES_CAL_ROW_Y(0)) / ES_CAL_ROW_H + 0.5f);
            if (row < 0 || row >= ES_CAL_ROWS || x < 40.0f || x > 444.0f) return;
            es_calib_select(row);
            if (v.state == ES_CAL_HUB || row > ES_CAL_RES_VIDEO) synth(PAD_CONFIRM);
            else if (fabsf(x - ES_CAL_X_M5) <= ES_CAL_X_HALF) synth(PAD_LEFT);
            else if (fabsf(x - ES_CAL_X_M1) <= ES_CAL_X_HALF) synth(PAD_LT);
            else if (fabsf(x - ES_CAL_X_P1) <= ES_CAL_X_HALF) synth(PAD_RT);
            else if (fabsf(x - ES_CAL_X_P5) <= ES_CAL_X_HALF) synth(PAD_RIGHT);
        }
        return;
    }
    if (atomic_load(&g_opt_open)) {      /* draw_columns / draw_list, and the footer's two buttons */
        if (g_kb) {
            const float row0 = 5.0f + (g_kb == 1 ? 80.0f : 40.0f);
            const int r = (int)floorf((y - row0) / 17.0f);
            if (r >= 0 && r < OPT_ROWS && g_kb_top + r < KB_ROWS) { g_kb_row = g_kb_top + r; synth(PAD_CONFIRM); }
            return;
        }
        if (y > 246.0f) { synth(x < 215.0f ? PAD_CONFIRM : PAD_CANCEL); return; }
        const int k = (int)floorf((y - 49.0f) / 20.0f + 0.5f);
        if (k < 0 || k >= OPT_ROWS) return;
        if (x < 120.0f) {                        /* a category: its rows ("Exit" closes) */
            if (k >= g_ncats) return;
            cat_select(k);
            g_col = g_cats[k] == CAT_EXIT ? 0 : 1;
            if (g_cats[k] == CAT_EXIT) synth(PAD_CANCEL);
        } else if (x < 312.0f) {                 /* a row: opens its values or acts */
            if (g_opt_top + k >= g_nvis) return;
            g_opt_row = g_opt_top + k; g_col = 1;
            synth(PAD_CONFIRM);
        } else if (g_nvis && g_col) {            /* a value of the highlighted row */
            const int r = g_vis[g_opt_row];
            if (row_is_num(r)) { g_col = 2; synth(x < 393.0f ? PAD_LEFT : PAD_RIGHT); return; }
            const int skip = g_col == 2 && g_vsel >= OPT_ROWS ? g_vsel - OPT_ROWS + 1 : 0;   /* shortcut: no value list is that long on Android */
            for (int i = 0, m = 0; i < row_nvals(r); i++) {
                if (row_hidden(r, i)) continue;
                if (m++ == k + skip) { g_col = 2; g_vsel = i; synth(PAD_CONFIRM); return; }
            }
        }
        return;
    }
    if (atomic_load(&g_open)) {                                   /* YES and NO: bars 90 x 25 at +-49 units, 111.5 below the panel's top */
        const float cy = 136.0f - 70.0f + 111.5f;
        if (y < cy - 14.0f || y > cy + 14.0f) return;
        if (g_restart == 4) { if (x >= 193.0f && x <= 287.0f) synth(PAD_CONFIRM); return; }
        for (int k = 0; k < 2; k++) {
            const float cx = 240.0f + (k == 0 ? -49.0f : 49.0f);
            if (x >= cx - 47.0f && x <= cx + 47.0f) { atomic_store(&g_sel, k); synth(PAD_CONFIRM); return; }
        }
    }
}
#endif

/* Called by psprecomp for every read of the pad; returns what the game sees. */
uint32_t es_exit_filter(uint32_t btns) {
    static int title_reads, prev_cancel, prev_dir, prev_confirm, prev_select, prev_enter, hold_mask;
#ifdef __ANDROID__
    if (atomic_load(&g_synth_n) > 0) {
        btns |= atomic_load(&g_synth);
        if (atomic_fetch_sub(&g_synth_n, 1) == 1) atomic_store(&g_synth, 0);
    }
#endif
    int esc = psp_window_take_escape() > 0;
    uint32_t cancel = btns & PAD_CANCEL;

    if (es_calib_active()) {             /* the calibration takes the pad; what stays held when it closes is hidden below */
        hold_mask = (int)btns;
        title_reads = 0;
        atomic_store(&g_on_title, 0);
        return es_calib_filter(btns, esc, 0);
    }

    if (atomic_load(&g_opt_open) && g_kb) {   /* the keyboard list */
        /* while a key is awaited the window reports no buttons (keyboard()); a scripted pad does not, so the test stands in for it */
        static int test_cap = -1;
        if (test_cap < 0) test_cap = getenv("EMOTIONALSENSE_TEST_CAPTURE_KEY") != NULL;
        if (test_cap && g_kb_cap) btns = 0, cancel = 0;
        int dir = (int)(btns & (PAD_UP | PAD_DOWN | PAD_LEFT | PAD_RIGHT));
        int nd = dir & ~prev_dir;
        const int cf = (btns & PAD_CONFIRM) && !prev_confirm, ce = (cancel && !prev_cancel) || esc;
        const int sel = (btns & PAD_SELECT) != 0;
        if (g_kb_msg > 0) g_kb_msg--;
        if (g_kb_wait) {
            if (!btns) g_kb_wait = 0;
        } else if (g_kb_cap) {
            char nm[64];
            if (g_kb == 2 ? psp_window_pad_capture_name(nm, sizeof nm) : psp_window_capture_key(nm, sizeof nm)) {
                cap_end();
                if (strcmp(nm, "Escape")) kb_apply(nm);
            } else if ((cancel && !prev_cancel) || (g_kb == 2 && (esc || --g_kb_cap == 0))) cap_end();   /* no controller: Esc, or 10 s */
        } else {
            if (nd & PAD_UP) g_kb_row = (g_kb_row + KB_ROWS - 1) % KB_ROWS;
            if (nd & PAD_DOWN) g_kb_row = (g_kb_row + 1) % KB_ROWS;
            if (g_kb_row < g_kb_top) g_kb_top = g_kb_row;
            if (g_kb_row >= g_kb_top + OPT_ROWS) g_kb_top = g_kb_row - OPT_ROWS + 1;
            if (cf) {
                if (g_kb_row >= LIST_ACTIONS) kb_apply(NULL);
                else cap_start();
            } else if ((sel && !prev_select) || ce) { g_kb = 0; }
        }
        prev_dir = dir; prev_select = sel; prev_cancel = cancel != 0; prev_confirm = (btns & PAD_CONFIRM) != 0;
        return 0;
    }
    if (atomic_load(&g_opt_open)) {      /* the options screen: the game sees nothing */
        if (g_pack_msg > 0) g_pack_msg--;
        const int dir = (int)(btns & (PAD_UP | PAD_DOWN | PAD_LEFT | PAD_RIGHT)), nd = dir & ~prev_dir;
        const int cf = (btns & PAD_CONFIRM) && !prev_confirm, back = (cancel && !prev_cancel) || esc;
        const int step = (nd & PAD_DOWN) ? 1 : (nd & PAD_UP) ? -1 : 0;
        prev_dir = dir; prev_cancel = cancel != 0; prev_confirm = (btns & PAD_CONFIRM) != 0;
        int close = 0;
        const int r = g_nvis ? g_vis[g_opt_row] : 0;
        if (g_col == 0) {
            if (step) cat_select((g_cat + g_ncats + step) % g_ncats);
            if (cf || (nd & PAD_RIGHT)) {
                if (g_cats[g_cat] != CAT_EXIT) g_col = 1;
                else close = cf;
            }
            close |= back;
        } else if (g_col == 1) {
            const int enter = cf || (nd & PAD_RIGHT);
            if (step) g_opt_row = (g_opt_row + g_nvis + step) % g_nvis;
            else if (back || (nd & PAD_LEFT)) g_col = 0;
            else if (enter && (r == ROW_KB || r == ROW_PAD)) {
                g_kb = -r; g_kb_row = 0; g_kb_top = 0; g_kb_cap = 0; g_kb_msg = 0; g_kb_wait = 1;
                psp_log("options: %s list opened\n", g_kb == 2 ? "controller" : "keyboard");
            } else if (cf && r == ROW_RESTART) {     /* the yes/no box first (the exit's own, with another question) */
                g_restart = 1;
                screen_hide();
                open_dialog();
            } else if (cf && r == ROW_LAUNCHER) {    /* a clean exit with its own code */
                psp_log("options: open the launcher (exit code %d)\n", ES_EXIT_OPEN_LAUNCHER);
                es_exit_code = ES_EXIT_OPEN_LAUNCHER;
                screen_hide();
                psp_window_request_close();
            } else if (cf && r >= 0 && !strcmp(es_opt_defs[r].key, "calibrate")) {
                screen_hide();
                if (atomic_load(&g_over)) g_over_calib = 1; else es_calib_open();
            } else if (cf && r >= 0 && es_opt_defs[r].kind == ES_OPT_K_ACT) {   /* "Restore defaults": the same yes/no box */
                g_restart = 2;
                screen_hide();
                open_dialog();
            } else if (enter && r >= 0 && es_opt_defs[r].kind == ES_OPT_K_PACK && !g_pack) {   /* the pack is built in the launcher */
                g_pack_msg = 150;
                psp_log("options: texpack: no pack built, it is built in the launcher\n");
            } else if (enter && (row_nvals(r) || row_is_num(r))) {
                g_col = 2;
                g_vsel = row_cur(r) < 0 ? 0 : row_cur(r);
            }
        } else if (row_is_num(r)) {          /* every press is already applied */
            if (nd & (PAD_UP | PAD_RIGHT)) num_change(r, 1);
            if (nd & (PAD_DOWN | PAD_LEFT)) num_change(r, -1);
            if (cf || back) g_col = 1;
        } else {
            const int n = row_nvals(r);
            if (step) do g_vsel = (g_vsel + n + step) % n; while (row_hidden(r, g_vsel));
            else if (cf || (nd & PAD_RIGHT)) { row_choose(r, g_vsel); g_col = 1; }
            else if (back || (nd & PAD_LEFT)) g_col = 1;
        }
        if (g_opt_row < g_opt_top) g_opt_top = g_opt_row;
        if (g_opt_row >= g_opt_top + OPT_ROWS) g_opt_top = g_opt_row - OPT_ROWS + 1;
        if (close) {
            hold_mask = (int)btns;
            title_reads = 0;
            if (restart_pending()) {      /* restart-only changes: restart now, or CANCEL puts them back */
                g_restart = 3;
                screen_hide();
                open_dialog();
            } else {
                screen_hide();
                psp_log("options: screen closed at vblank %llu\n", (unsigned long long)psp_display_vblanks());
            }
        }
        return 0;
    }
    if (atomic_load(&g_over) == OVER_SHOWN && !atomic_load(&g_open) && !es_exit_code) over_set(OVER_LEAVE);   /* nothing of ours left */
    const int over = atomic_load(&g_over);
    if (over == OVER_ENTER || over == OVER_LEAVE) {      /* black: the player's pad does nothing, the game gets our presses */
        const uint32_t dt = (uint32_t)psp_display_vblanks() - atomic_load(&g_over_vb);
        const int pulse = dt % 24 >= 4 && dt % 24 < 8;
        prev_cancel = cancel != 0; prev_confirm = (btns & PAD_CONFIRM) != 0;
        prev_dir = (int)(btns & (PAD_UP | PAD_DOWN | PAD_LEFT | PAD_RIGHT));
        if (over == OVER_ENTER) {
            if (ES_TITLE_SUB_OPTION && title_sub() == ES_TITLE_SUB_OPTION) {
                open_options();
                over_set(OVER_SHOWN);
            } else if (dt > 120) {                       /* it never opened: the pad goes back */
                over_set(OVER_OFF);
                hold_mask = (int)btns;
            } else return dt % 24 < 8 ? PAD_START : 0;
            return 0;
        }
        /* never confirm: the game's "SAVE & EXIT" writes back what it read on entry. Cancel leaves; after a change it asks
         * "Save changes and quit?", where a second cancel answers No and our values stay */
        if (!on_title() && dt <= 600) return pulse ? PAD_CANCEL : 0;
        over_set(OVER_OFF);
        hold_mask = (int)btns;
        title_reads = 0;
        if (g_over_calib && on_title()) es_calib_open();
        g_over_calib = 0;
        return 0;
    }
    if (!atomic_load(&g_open)) {
        if (hold_mask) {                      /* just closed: hide the keys still held */
            hold_mask &= (int)btns;
            btns &= ~(uint32_t)(PAD_CANCEL | PAD_CONFIRM | PAD_UP | PAD_DOWN | PAD_LEFT | PAD_RIGHT | PAD_START);
            if (hold_mask) btns &= ~(uint32_t)hold_mask;
        }
        const int title = on_title();
        if (title != atomic_load(&g_on_title)) psp_log("title: %s at vblank %llu\n", title ? "shown" : "left", (unsigned long long)psp_display_vblanks());
        es_calib_filter(btns, 0, title);      /* --calibrate: opens on the first title */
        atomic_store(&g_on_title, title);
#ifdef __ANDROID__
        if (atomic_exchange(&g_open_opt_req, 0) && g_enabled) {
            if (ES_TITLE_SUB_OPTION && title) {          /* through the carousel, so the game opens its OPTION underneath */
                g_goto_vb = (uint32_t)psp_display_vblanks();
                g_goto_open = 1;
            } else {
                open_options();
                return 0;
            }
        }
#endif
        if (title) title_reads++; else title_reads = 0;
        /* OPTION: the game never sees the press, the new screen takes its place */
        const int enter = (btns & (PAD_START | PAD_CONFIRM)) != 0;
        const int entered = enter && !prev_enter;
        prev_enter = enter;
        const int sel = (btns & PAD_SELECT) != 0;
        /* SELECT, the old menu's button: the carousel turns right until OPTION, then the note */
        if (g_enabled && title) {
            const uint32_t vb = (uint32_t)psp_display_vblanks();
            if (sel && !prev_select && title_reads >= ARM_FRAMES && !g_goto_vb) { g_goto_vb = vb; g_goto_open = 0; }
            if (g_goto_vb) {
                if (on_option_item()) {
                    g_goto_vb = 0;
                    if (g_goto_open) { over_set(OVER_ENTER); atomic_store(&g_on_title, 0); return 0; }
                    moved_note();
                    if (atomic_load(&g_open)) {
                        prev_select = sel; prev_confirm = (btns & PAD_CONFIRM) != 0; prev_cancel = cancel != 0;
                        prev_dir = (int)(btns & (PAD_UP | PAD_DOWN | PAD_LEFT | PAD_RIGHT));
                        return 0;
                    }
                } else if (enter || cancel || (btns & (PAD_LEFT | PAD_RIGHT)) || vb - g_goto_vb > 300) g_goto_vb = 0;   /* the player's */
                else if ((vb - g_goto_vb) % 24 < 4) btns |= PAD_RIGHT;
            }
            btns &= ~(uint32_t)PAD_SELECT;
        } else g_goto_vb = 0;
        prev_select = sel;
        if (g_enabled && title && on_option_item()) {
            if (entered) {
                prev_confirm = 1;
                prev_cancel = cancel != 0;
                prev_dir = (int)(btns & (PAD_UP | PAD_DOWN | PAD_LEFT | PAD_RIGHT));
                if (ES_TITLE_SUB_OPTION) {       /* START, whichever was pressed: the game opens its OPTION */
                    over_set(OVER_ENTER);
                    atomic_store(&g_on_title, 0);
                    return PAD_START;
                }
                open_options();
                return 0;
            }
            btns &= ~(uint32_t)(PAD_START | PAD_CONFIRM);
        }
        if (!g_enabled) return btns;
        if (title_reads >= ARM_FRAMES && ((cancel && !prev_cancel) || esc)) {
            open_dialog();
            prev_cancel = cancel != 0;
            prev_dir = (int)(btns & (PAD_UP | PAD_DOWN | PAD_LEFT | PAD_RIGHT));
            prev_confirm = (btns & PAD_CONFIRM) != 0;
            return btns & ~(uint32_t)PAD_CANCEL;
        }
        prev_cancel = cancel != 0;
        return btns;
    }

    /* open: the game sees nothing */
    if (g_restart == 4) {                     /* one button: confirm or cancel closes it */
        const int cf = (btns & PAD_CONFIRM) != 0, ce = cancel != 0;
        if ((cf && !prev_confirm) || (ce && !prev_cancel) || esc) {
            g_restart = 0;
            atomic_store(&g_open, 0);
            title_reads = 0;
            hold_mask = (int)btns;
            psp_log("options: note closed\n");
        }
        prev_confirm = cf; prev_cancel = ce;
        return 0;
    }
    int sel = atomic_load(&g_sel);
    int dir = (int)(btns & (PAD_UP | PAD_DOWN | PAD_LEFT | PAD_RIGHT));
    int newdir = dir & ~prev_dir;
    if (newdir & (PAD_LEFT | PAD_UP)) sel = 0;
    if (newdir & (PAD_RIGHT | PAD_DOWN)) sel = 1;
    atomic_store(&g_sel, sel);
    int confirm = (btns & PAD_CONFIRM) != 0, confirm_edge = confirm && !prev_confirm;
    int cancel_edge = (cancel && !prev_cancel) || esc;
    prev_dir = dir; prev_confirm = confirm; prev_cancel = cancel != 0;
    if (confirm_edge && sel == 0) {
        psp_log("exit: yes, closing the game%s\n", g_restart == 1 || g_restart == 3 ? " to restart it (exit code 76)" : "");
        if (g_restart == 2) {                 /* restore: no exit, back to the options with the defaults shown */
            opt_restore();
            g_restart = 0;
            atomic_store(&g_open, 0);
            atomic_store(&g_opt_open, 1);
            return 0;
        }
        if (g_restart == 1 || g_restart == 3) es_exit_code = ES_EXIT_RESTART;
        atomic_store(&g_open, 0);
        psp_window_request_close();
        return 0;
    }
    if ((confirm_edge && sel == 1) || cancel_edge) {
        psp_log("exit: dialog closed, staying\n");
        atomic_store(&g_open, 0);
        if (g_restart == 3 && !cancel_edge) {   /* CANCEL: the restart-only changes go back to what the game runs with */
            restart_undo();
            psp_log("options: restart-only changes undone, dialog closed\n");
            g_restart = 0;
        } else if (g_restart) { g_restart = 0; atomic_store(&g_opt_open, 1); return 0; }   /* back to the options */
        title_reads = 0;                      /* wait for a steady title again */
        hold_mask = (int)btns;
    }
    return 0;
}

/* ---- drawing -------------------------------------------------------------- */
/* The look of the game's own "Return to game title?" box: an opaque black panel with rounded corners and a thin
 * gold-to-orange outline, the question in white with wide spacing, YES and NO in condensed bold capitals side by
 * side, the chosen one on an orange bar. Shapes from distance functions, texts from the masks of exit_text.c; all in
 * 480x272 units times the scale s (the overlay also runs on the software renderer's frame). The rest of the frame is
 * not dimmed and the panel has no button hints (the game's box has none). */

static float clampf(float v, float lo, float hi) { return v < lo ? lo : v > hi ? hi : v; }

static void put(uint32_t *px, int w, int x, int y, float r, float g, float b, float a) {
    if (a <= 0.0f) return;
    if (a > 1.0f) a = 1.0f;
    uint32_t o = px[y * w + x];
    float orr = (float)(o & 255), og = (float)((o >> 8) & 255), ob = (float)((o >> 16) & 255);
    px[y * w + x] = 0xFF000000u | ((uint32_t)(b * a + ob * (1 - a) + 0.5f) << 16) |
                    ((uint32_t)(g * a + og * (1 - a) + 0.5f) << 8) | (uint32_t)(r * a + orr * (1 - a) + 0.5f);
}

/* signed distance to a rounded rectangle centred at the origin (half sizes hx, hy, corner radius r) */
static float sd_rrect(float x, float y, float hx, float hy, float r) {
    float qx = fabsf(x) - (hx - r), qy = fabsf(y) - (hy - r);
    float ox = qx > 0 ? qx : 0, oy = qy > 0 ? qy : 0;
    float in = qx > qy ? qx : qy;
    return sqrtf(ox * ox + oy * oy) + (in < 0 ? in : 0) - r;
}

static float mask_at(const es_exit_text *t, float u, float v) {   /* bilinear, u / v in mask pixels */
    u -= 0.5f; v -= 0.5f;
    int x0 = (int)floorf(u), y0 = (int)floorf(v);
    float fx = u - (float)x0, fy = v - (float)y0, sum = 0;
    for (int j = 0; j < 2; j++)
        for (int i = 0; i < 2; i++) {
            int x = x0 + i, y = y0 + j;
            float c = (x >= 0 && y >= 0 && x < t->w && y < t->h) ? (float)t->a[y * t->w + x] / 255.0f : 0.0f;
            sum += c * (i ? fx : 1 - fx) * (j ? fy : 1 - fy);
        }
    return sum;
}

/* the text centred on (cx, cy) in pixels, `alpha` of its colour; 2 / s mask pixels per destination pixel */
static void draw_text(uint32_t *px, int w, int h, const es_exit_text *t, float cx, float cy, float s, unsigned rgb, float alpha) {
    const float k = 2.0f / s;                           /* mask pixels per destination pixel */
    const float tw = (float)t->w / k, th = (float)t->h / k;
    const int x0 = (int)(cx - tw * 0.5f) - 1, y0 = (int)(cy - th * 0.5f) - 1;
    const int sub = s >= 1.99f ? 1 : 2;                         /* at 1x two taps per axis: the mask is 2x */
    for (int y = y0; y < y0 + (int)th + 3; y++)
        for (int x = x0; x < x0 + (int)tw + 3; x++) {
            if (x < 0 || y < 0 || x >= w || y >= h) continue;
            float c = 0;
            for (int j = 0; j < sub; j++)
                for (int i = 0; i < sub; i++) {
                    float u = ((float)x + ((float)i + 0.5f) / (float)sub - (cx - tw * 0.5f)) * k;
                    float v = ((float)y + ((float)j + 0.5f) / (float)sub - (cy - th * 0.5f)) * k;
                    c += mask_at(t, u, v);
                }
            c /= (float)(sub * sub);
            put(px, w, x, y, (float)(rgb >> 16 & 255), (float)(rgb >> 8 & 255), (float)(rgb & 255), c * alpha);
        }
}


/* ---- the options dialog and the version on the title ----------------------------------------------------------- */

/* a string of opt_text.c in the current language, its 4-bit mask expanded once (the present thread draws, nobody else reads) */
static const es_exit_text *opt_text(int id) {
    static es_exit_text cache[ES_OPT_NSTR][ES_OPT_LANGS];   /* a language chosen in the dialog changes g_lang: nothing is freed while the present thread may draw */
    es_exit_text *t = &cache[id][g_lang];
    if (!__atomic_load_n(&t->a, __ATOMIC_ACQUIRE)) {      /* two threads draw (the options worker): `a` is published last */
        const es_opt_mask *m = &es_opt_masks[id][g_lang];
        unsigned char *a = (unsigned char *)malloc((size_t)m->w * (size_t)m->h);
        if (!a) return NULL;
        for (int i = 0; i < m->w * m->h; i++) {
            unsigned v = (m->a[i >> 1] >> ((i & 1) ? 0 : 4)) & 15u;
            a[i] = (unsigned char)(v * 17u);
        }
        t->w = m->w; t->h = m->h;
        __atomic_store_n(&t->a, a, __ATOMIC_RELEASE);
    }
    return t;
}

/* a run of printable ASCII (key names, action names) from the glyph atlas of opt_text.c, left edge at x, centred on cy; returns its width in pixels */
static float draw_ascii(uint32_t *px, int w, int h, const char *str, float x, float cy, float s, unsigned rgb, float alpha, int draw) {
    static es_exit_text cache[95];
    float cx = x;
    for (const unsigned char *c = (const unsigned char *)str; *c; c++) {
        int gi = (*c >= 32 && *c <= 126) ? *c - 32 : '?' - 32;
        es_exit_text *t = &cache[gi];
        const es_opt_mask *m = &es_opt_glyphs[gi];
        if (!__atomic_load_n(&t->a, __ATOMIC_ACQUIRE)) {
            unsigned char *a = (unsigned char *)malloc((size_t)m->w * (size_t)m->h);
            if (!a) continue;
            for (int i = 0; i < m->w * m->h; i++) a[i] = (unsigned char)(((m->a[i >> 1] >> ((i & 1) ? 0 : 4)) & 15u) * 17u);
            t->w = m->w; t->h = m->h;
            __atomic_store_n(&t->a, a, __ATOMIC_RELEASE);
        }
        if (draw && gi != 0) draw_text(px, w, h, t, cx + (float)t->w * s * 0.25f, cy, s, rgb, alpha);
        cx += (float)t->w * s * 0.5f;
    }
    return cx - x;
}

/* left-aligned at x (pixels), vertically centred on cy */
static void draw_text_left(uint32_t *px, int w, int h, const es_exit_text *t, float x, float cy, float s, unsigned rgb, float alpha) {
    if (t) draw_text(px, w, h, t, x + (float)t->w * s * 0.25f, cy, s, rgb, alpha);
}

static void draw_tri(uint32_t *px, int w, int h, float cx, float cy, float r, int dir, unsigned rgb) {   /* a small arrow */
    for (int y = (int)(cy - r); y <= (int)(cy + r); y++)
        for (int x = (int)(cx - r); x <= (int)(cx + r); x++) {
            if (x < 0 || y < 0 || x >= w || y >= h) continue;
            float u = ((float)x + 0.5f - cx) * (float)dir / r;     /* -1 base .. +1 tip */
            float v = fabsf((float)y + 0.5f - cy) / r;
            float c = clampf((1.0f - u) * 0.5f - v + 0.5f, 0.0f, 1.0f);
            if (u >= -1.0f && u <= 1.0f) put(px, w, x, y, (float)(rgb >> 16 & 255), (float)(rgb >> 8 & 255), (float)(rgb & 255), c);
        }
}

static void fill_rrect(uint32_t *px, int w, int h, float cx, float cy, float hx, float hy, float r, unsigned rgb, float alpha);
int djmax_button_effective_style(void);   /* buttons.c */
/* The dialog panels: black, rounded, a gold-to-orange outline 2 units wide. The redraw runs on the present thread, so the
 * opaque black inside is filled directly and only the border band pays for the distance and the blend. */
static void draw_panel(uint32_t *px, int w, int h, float pcx, float pcy, float pw, float ph, float rr, float ow) {
    const float top = pcy - ph * 0.5f, band = (rr > ow ? rr : ow) + 1.0f;
    const int x0 = (int)(pcx - pw * 0.5f) - 2, x1 = (int)(pcx + pw * 0.5f) + 2;
    const int y0 = (int)top - 2, y1 = (int)(pcy + ph * 0.5f) + 2;
    const int ix0 = (int)(pcx - pw * 0.5f + band) + 1, ix1 = (int)(pcx + pw * 0.5f - band) - 1;
    for (int y = y0 < 0 ? 0 : y0; y < y1 && y < h; y++) {
        const int solid = fabsf((float)y + 0.5f - pcy) < ph * 0.5f - band;
        for (int x = x0 < 0 ? 0 : x0; x < x1 && x < w; x++) {
            if (solid && x >= ix0 && x < ix1) { px[y * w + x] = 0xFF000000u; continue; }
            float d = sd_rrect((float)x + 0.5f - pcx, (float)y + 0.5f - pcy, pw * 0.5f, ph * 0.5f, rr);
            float cover = clampf(0.5f - d, 0.0f, 1.0f);                 /* inside the outer edge */
            if (cover <= 0.0f) continue;
            float inner = clampf(0.5f - (d + ow), 0.0f, 1.0f);          /* inside the outline: black */
            float t = clampf(((float)y - top) / ph, 0.0f, 1.0f);        /* gold at the top, orange at the bottom */
            float gr = 255.0f, gg = 214.0f - 70.0f * t, gb = 70.0f - 70.0f * t;
            put(px, w, x, y, gr * (1 - inner), gg * (1 - inner), gb * (1 - inner), cover);
        }
    }
}

/* SDL_GetKeyName answers in a shared buffer, and two threads ask here (the options worker and the generation hash) */
static void key_name(int action, char *nm, size_t n) {
    static pthread_mutex_t mu = PTHREAD_MUTEX_INITIALIZER;
    pthread_mutex_lock(&mu);
    psp_window_key_name(psp_window_action_name(action), nm, n);
    pthread_mutex_unlock(&mu);
}
static void list_value(int i, char *buf, size_t n) {
    if (g_kb == 2) psp_window_pad_button_name(psp_window_action_name(i), buf, n);
    else key_name(i, buf, n);
}

/* a key's name, short enough for a box of the diagram */
static void box_name(const char *nm, char *out, size_t n) {
    if (!strcmp(nm, "none")) snprintf(out, n, "-");
    else if (!strncmp(nm, "Left ", 5)) snprintf(out, n, "L %s", nm + 5);
    else if (!strncmp(nm, "Right ", 6)) snprintf(out, n, "R %s", nm + 6);
    else if (!strncmp(nm, "Keypad ", 7)) snprintf(out, n, "KP %s", nm + 7);
    else if (!strcmp(nm, "Return")) snprintf(out, n, "Enter");
    else if (!strcmp(nm, "Backspace")) snprintf(out, n, "Bksp");
    else snprintf(out, n, "%s", nm);
    if (out[0] >= 'a' && out[0] <= 'z' && !out[1]) out[0] = (char)(out[0] - 32);
}

static void ring_rrect(uint32_t *px, int w, int h, float cx, float cy, float hx, float hy, float r, float t, unsigned rgb);
static void fill_rrect(uint32_t *px, int w, int h, float cx, float cy, float hx, float hy, float r, unsigned rgb, float alpha);
static void draw_key_map(uint32_t *px, int w, int h, float left, float top, float S) {
    /* the keys by where their lane is on the screen, as DJMAX RESPECT draws them: Track 1 to 6 left to right */
    static const struct { int act; const char *cap; float x, y, hw; } box[] = {
        { 12, "Side L", 46, 0, 27 }, { 2, "1", 113, 0, 21 }, { 0, "2", 158, 0, 21 }, { 3, "3", 203, 0, 21 },
        { 6, "4", 249, 0, 21 }, { 7, "5", 294, 0, 21 }, { 5, "6", 339, 0, 21 }, { 13, "Side R", 406, 0, 27 },
        { 8, "Speed -", 113, 1, 32 }, { 9, "Speed +", 182, 1, 32 }, { 4, "Fever", 270, 1, 32 }, { 10, "Pause", 339, 1, 32 } };
    for (size_t k = 0; k < sizeof box / sizeof box[0]; k++) {
        const float cx = left + box[k].x * S, cy = top + (box[k].y ? 33.0f : 10.0f) * S, hw = box[k].hw * S, hh = 6.5f * S;
        const int on = g_kb_row < KB_SHOWN && k_kb_order[g_kb_row] == box[k].act;      /* the row being set */
        char nm[64], out[64];
        key_name(box[k].act, nm, sizeof nm);
        box_name(nm, out, sizeof out);
        fill_rrect(px, w, h, cx, cy, hw, hh, 2.5f * S, on ? 0xE08A00 : 0x303030, 1.0f);
        ring_rrect(px, w, h, cx, cy, hw, hh, 2.5f * S, 0.6f * S, 0xA0A0A0);
        float ts = S * 0.75f;
        const float tw = draw_ascii(px, w, h, out, 0, cy, ts, 0xFFFFFF, 1.0f, 0), room = 2.0f * hw - 3.0f * S;
        if (tw > room) ts *= room / tw;
        draw_ascii(px, w, h, out, cx - fminf(tw, room) * 0.5f, cy, ts, 0xFFFFFF, 1.0f, 1);
        const float cs = S * 0.55f, cw = draw_ascii(px, w, h, box[k].cap, 0, cy, cs, 0xB0B0B0, 1.0f, 0);
        draw_ascii(px, w, h, box[k].cap, cx - cw * 0.5f, cy - 10.5f * S, cs, 0xB0B0B0, 1.0f, 1);
    }
}

static float draw_button(uint32_t *px, int w, int h, int what, float x, float cy, float s, int draw);
static void draw_fit_left(uint32_t *px, int w, int h, int id, float x, float cy, float s, float room, unsigned rgb);

/* ---- the screen ----: three columns, as the game's own OPTION: categories, rows, values. 480x272 units times s. */
static void fill_box(uint32_t *px, int w, int h, float x0, float y0, float x1, float y1, unsigned rgb) {
    for (int y = y0 < 0 ? 0 : (int)y0; y < (int)y1 && y < h; y++)
        for (int x = x0 < 0 ? 0 : (int)x0; x < (int)x1 && x < w; x++) px[y * w + x] = 0xFF000000u | (rgb & 0xFF) << 16 | (rgb & 0xFF00) | (rgb >> 16 & 0xFF);
}

/* black with a few orange vertical beams, brighter in the middle of the height */
static void draw_background(uint32_t *px, int w, int h, float s) {
    static const struct { float x, hw, a; } beam[] = { { 34, 26, 0.20f }, { 74, 5, 0.34f }, { 96, 14, 0.14f }, { 452, 20, 0.09f } };
    for (int y = 0; y < h; y++) {
        const float v = 1.0f - 0.7f * fabsf(2.0f * (float)y / (float)h - 1.0f);
        for (int x = 0; x < w; x++) {
            float a = 0;
            for (size_t b = 0; b < sizeof beam / sizeof beam[0]; b++) {
                const float d = 1.0f - fabsf(((float)x + 0.5f) / s - beam[b].x) / beam[b].hw;
                if (d > 0) a += beam[b].a * d * d;
            }
            a *= v;
            px[y * w + x] = 0xFF000000u | (uint32_t)(clampf(a * 110.0f, 0, 255)) << 8 | (uint32_t)clampf(a * 255.0f, 0, 255);
        }
    }
}

static float text_w(int id, float s) { const es_exit_text *t = opt_text(id); return t ? (float)t->w * s * 0.5f : 0; }

#define ROW_CY(i) (49.0f + 20.0f * (float)(i))

/* the selection bar of a row: magenta while the column has the cursor, dim once it was passed */
static void sel_bar(uint32_t *px, int w, int h, float x0, float x1, float cy, float s, int live) {
    fill_box(px, w, h, x0 * s, (cy - 8.5f) * s, x1 * s, (cy + 8.5f) * s, live ? 0xC4157A : 0x4A1435);
}

/* a small triangle pointing up (dir -1) or down (1) */
static void draw_tri_v(uint32_t *px, int w, int h, float cx, float cy, float r, int dir) {
    for (int y = (int)(cy - r); y <= (int)(cy + r); y++)
        for (int x = (int)(cx - r); x <= (int)(cx + r); x++) {
            if (x < 0 || y < 0 || x >= w || y >= h) continue;
            const float u = ((float)y + 0.5f - cy) * (float)dir / r, v = fabsf((float)x + 0.5f - cx) / r;
            if (u >= -1.0f && u <= 1.0f) put(px, w, x, y, 144, 144, 144, clampf((1.0f - u) * 0.5f - v + 0.5f, 0.0f, 1.0f));
        }
}

static void scroll_marks(uint32_t *px, int w, int h, float x, int top, int n, float s) {
    if (top > 0) draw_tri_v(px, w, h, x * s, (ROW_CY(0) - 13.0f) * s, 3.5f * s, -1);
    if (top + OPT_ROWS < n) draw_tri_v(px, w, h, x * s, (ROW_CY(OPT_ROWS - 1) + 13.0f) * s, 3.5f * s, 1);
}

static void draw_num(uint32_t *px, int w, int h, int o, float x, float cy, float s, unsigned rgb) {
    char num[20];
    snprintf(num, sizeof num, g_val[o] ? "%+d ms" : "%d ms", g_val[o]);
    draw_ascii(px, w, h, num, x, cy, s, rgb, 1.0f, 1);
}

/* the third column: the values of the highlighted row, a mark on the current one */
static void draw_values(uint32_t *px, int w, int h, int r, float s) {
    const int live = g_col == 2;
    if (row_is_num(r)) {
        const float cy = ROW_CY(0) * s;
        if (live) sel_bar(px, w, h, 318, 468, ROW_CY(0), s, 1);
        draw_num(px, w, h, r, 336.0f * s, cy, s, live ? 0x40F0FF : 0x3090A0);
        if (live) { draw_tri(px, w, h, 327.0f * s, cy, 4.0f * s, -1, 0xFFFFFF); draw_tri(px, w, h, 458.0f * s, cy, 4.0f * s, 1, 0xFFFFFF); }
        return;
    }
    const int n = row_nvals(r);
    if (!n) return;
    int ids[32], m = 0, cur = 0, sel = 0;
    for (int i = 0; i < n && m < 32; i++) {
        if (row_hidden(r, i)) continue;
        if (i == row_cur(r)) cur = m + 1;
        if (i == g_vsel) sel = m;
        ids[m++] = row_value(r, i);
    }
    const int pack_off = r >= 0 && es_opt_defs[r].kind == ES_OPT_K_PACK && !g_pack;
    if (pack_off) { draw_fit_left(px, w, h, ES_OPT_NOT_BUILT, 334.0f * s, ROW_CY(0) * s, s, 130.0f, 0x808080); return; }
    const int top = live && sel >= OPT_ROWS ? sel - OPT_ROWS + 1 : !live && cur > OPT_ROWS ? cur - OPT_ROWS : 0;
    for (int k = 0; k < OPT_ROWS && top + k < m; k++) {
        const int i = top + k;
        const float cy = ROW_CY(k);
        if (live && i == sel) sel_bar(px, w, h, 318, 468, cy, s, 1);
        if (i + 1 == cur) fill_rrect(px, w, h, 325.0f * s, cy * s, 2.5f * s, 2.5f * s, 2.5f * s, 0x40F0FF, 1.0f);
        draw_fit_left(px, w, h, ids[i], 334.0f * s, cy * s, s, 130.0f, live ? (i == sel ? 0xFFFFFF : 0x40F0FF) : 0x3090A0);
    }
    scroll_marks(px, w, h, 461.0f, top, m, s);
}

static void draw_footer(uint32_t *px, int w, int h, float s) {
    const float cy = 258.0f * s;
    float x = 134.0f * s;
    for (int k = 0; k < 2; k++) {
        x += draw_button(px, w, h, k, x, cy, s, 1) + 4.0f * s;
        const int id = k ? ES_OPT_BACK : ES_OPT_PICK;
        draw_text_left(px, w, h, opt_text(id), x, cy, s, 0xD0D0D0, 1.0f);
        x += text_w(id, s) + 14.0f * s;
    }
}

/* one line of help above the footer, ending at the right margin */
static void draw_help(uint32_t *px, int w, int h, int id, float s, unsigned rgb) {
    const float tw = text_w(id, s), room = 344.0f * s;
    draw_fit_left(px, w, h, id, 470.0f * s - (tw < room ? tw : room), 232.0f * s, s, 344.0f, rgb);
}

static void draw_columns(uint32_t *px, int w, int h, float s) {
    static const int k_help[NCATS] = { ES_OPT_HELP_SCREEN, ES_OPT_HELP_RULES, ES_OPT_HELP_CONTROLS, ES_OPT_HELP_VIDEO,
                                       ES_OPT_HELP_TEXTURES, ES_OPT_HELP_AUDIO, ES_OPT_HELP_GENERAL, ES_OPT_HELP_EXIT };
    fill_box(px, w, h, 119.0f * s, 34.0f * s, 120.0f * s, 214.0f * s, 0x505050);
    for (int i = 0; i < g_ncats; i++) {
        const int c = g_cats[i], on = i == g_cat;
        const int id = c == CAT_SCREEN ? ES_OPT_CAT_SCREEN : c == CAT_EXIT ? ES_OPT_CAT_EXIT : es_opt_tab_str[k_cat_tab[c]];
        const float tw = text_w(id, s) / s, room = 100.0f;
        if (on) {
            sel_bar(px, w, h, 4, 117, ROW_CY(i), s, g_col == 0);
            draw_tri(px, w, h, 112.0f * s, ROW_CY(i) * s, 3.5f * s, 1, g_col == 0 ? 0xFFFFFF : 0x808080);
        }
        draw_fit_left(px, w, h, id, (106.0f - (tw < room ? tw : room)) * s, ROW_CY(i) * s, s, room,
                      on ? 0xFFFFFF : g_col ? 0x606060 : 0xB0B0B0);
    }
    const int has = g_nvis > 0;
    for (int k = 0; k < OPT_ROWS && g_opt_top + k < g_nvis; k++) {
        const int i = g_opt_top + k, r = g_vis[i], on = g_col && i == g_opt_row;
        const float cy = ROW_CY(k);
        if (on) sel_bar(px, w, h, 126, 308, cy, s, g_col == 1);
        draw_fit_left(px, w, h, row_label(r), 134.0f * s, cy * s, s, 164.0f, on ? 0xFFFFFF : g_col == 2 ? 0x606060 : 0xB0B0B0);
        if (on && (r == ROW_KB || r == ROW_PAD)) draw_tri(px, w, h, 301.0f * s, cy * s, 4.0f * s, 1, 0xFFFFFF);
    }
    scroll_marks(px, w, h, 301.0f, g_opt_top, g_nvis, s);
    /* the third column stays empty while the cursor is on the categories */
    if (has && g_col) draw_values(px, w, h, g_vis[g_opt_row], s);

    int help = -1;
    unsigned col = 0xD0D0D0;
    if (g_col == 0) help = k_help[g_cats[g_cat]];
    else {
        const int r = g_vis[g_opt_row];
        const struct orig *g = row_orig(r);
        if (r == ROW_RESTART) { help = ES_OPT_RESTART_HINT; col = 0xFFC040; }
        else if (g) {
            help = g->help;
            if (r == ROW_AUTOSAVE && (g_col == 2 ? g_vsel : row_cur(r)) == 1) { help = ES_OPT_AUTOSAVE_WARN; col = 0xFFC040; }
        } else if (r >= 0) {
            const es_opt_def *d = &es_opt_defs[r];
            help = d->kind == ES_OPT_K_PACK && g_pack_msg > 0 ? ES_OPT_TEXPACK_HINT      /* tried to turn on a pack that is not built */
                 : !strcmp(d->key, "texpack_model") ? ES_OPT_MODEL_HINT                   /* the pack is rebuilt in the launcher */
                 : d->live == 0 ? ES_OPT_NOTE : -1;
            col = 0xFFC040;
        }
    }
    if (help >= 0) draw_help(px, w, h, help, s, col);
    draw_footer(px, w, h, s);
}

/* the keyboard and controller lists, on the same background */
static void draw_list(uint32_t *px, int w, int h, float S) {
    const float s = S, pw = 452.0f * S, pcx = (float)w * 0.5f, left = pcx - pw * 0.5f, top = 5.0f * S;
    draw_text(px, w, h, opt_text(g_kb == 2 ? ES_OPT_CONTROLLER : ES_OPT_KEYBOARD), pcx, top + 17.0f * S, s, 0xFFFFFF, 1.0f);
    if (g_kb == 1) draw_key_map(px, w, h, left, top + 31.0f * S, S);
    const float row0 = top + (g_kb == 1 ? 80.0f : 40.0f) * S, rh = 17.0f * S, colv = left + 330.0f * S;
    for (int r = 0; r < OPT_ROWS && g_kb_top + r < KB_ROWS; r++) {
        const int vi = g_kb_top + r;
        const float cy = row0 + ((float)r + 0.5f) * rh;
        const int on = vi == g_kb_row;
        if (on) fill_box(px, w, h, left + 10.0f * S, cy - rh * 0.5f + S, left + pw - 10.0f * S, cy + rh * 0.5f - S, 0xC4157A);
        const unsigned col = on ? 0xFFFFFF : 0xB0B0B0;
        if (vi >= LIST_ACTIONS) { draw_text_left(px, w, h, opt_text(g_kb == 2 ? ES_OPT_PAD_RESET : ES_OPT_KB_RESET), left + 18.0f * S, cy, s, col, 1.0f); continue; }
        draw_text_left(px, w, h, opt_text((g_kb == 2 ? es_opt_pad_act : es_opt_kb_act)[ROW_ACTION(vi)]), left + 18.0f * S, cy, s, col, 1.0f);
        char nm[64];
        list_value(ROW_ACTION(vi), nm, sizeof nm);
        const char *shown = (on && g_kb_cap) ? "..." : nm;
        if (!strcmp(shown, "none")) draw_text(px, w, h, opt_text(ES_OPT_KB_NONE), colv + 55.0f * S, cy, s, col, 1.0f);
        else draw_ascii(px, w, h, shown, colv + 55.0f * S - draw_ascii(px, w, h, shown, 0, cy, s, col, 1.0f, 0) * 0.5f, cy, s, col, 1.0f, 1);
    }
    if (g_kb_top > 0) draw_tri_v(px, w, h, left + pw - 14.0f * S, row0 - 5.0f * S, 4.0f * S, -1);
    if (g_kb_top + OPT_ROWS < KB_ROWS) draw_tri_v(px, w, h, left + pw - 14.0f * S, row0 + (float)OPT_ROWS * rh + 5.0f * S, 4.0f * S, 1);
    if (g_kb_msg > 0) draw_text(px, w, h, opt_text(ES_OPT_KB_RESERVED), pcx, 258.0f * S, s, 0xFFC040, 1.0f);
    else if (g_kb_cap) draw_text(px, w, h, opt_text(g_kb == 2 ? ES_OPT_PAD_PRESS : ES_OPT_KB_PRESS), pcx, 258.0f * S, s, 0xFFC040, 1.0f);
}

static void draw_options(uint32_t *px, int w, int h) {
    float s = (float)w / 480.0f;
    if (s < 1.0f) s = 1.0f;
    draw_background(px, w, h, s);
    if (g_kb) { draw_list(px, w, h, s); return; }
    draw_fit_left(px, w, h, ES_OPT_TITLE, 12.0f * s, 20.0f * s, s, 200.0f, 0xFFFFFF);
    draw_columns(px, w, h, s);
}

/* ---- the options dialog off the present thread ------------------------------------------------------------------
 * Drawing it takes long enough (tens of ms on a Steam Deck) to stall the game's picture at every key press, so a worker
 * draws it into a back buffer while the present thread keeps laying the previous one over the frame. The generation
 * function (present thread, before the overlay draws) asks for a redraw and swaps the buffers: both overlay passes of a
 * frame see the same picture. Without the generation function (or on the first frame) it is drawn in place as before. */
static struct { uint32_t *px; uint64_t hash; } g_front, g_back;
static int g_bg_w, g_bg_h, g_front_ok, g_bg_live;     /* present thread only (w, h are read by the worker while it owns the back) */
static atomic_int g_bg_state;                          /* 0 idle, 1 the worker owns the back buffer, 2 it is drawn */
static atomic_int g_bg_quit;
static pthread_t g_bg_th;
static int g_bg_started;
static uint64_t g_opt_hash, g_bg_serial;
static pthread_mutex_t g_bg_mu = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t g_bg_cv = PTHREAD_COND_INITIALIZER;

static void *opt_worker(void *arg) {
    (void)arg;
    for (;;) {
        pthread_mutex_lock(&g_bg_mu);
        while (atomic_load(&g_bg_state) != 1 && !atomic_load(&g_bg_quit)) pthread_cond_wait(&g_bg_cv, &g_bg_mu);
        pthread_mutex_unlock(&g_bg_mu);
        if (atomic_load(&g_bg_quit)) break;
        draw_options(g_back.px, g_bg_w, g_bg_h);
        atomic_store(&g_bg_state, 2);
    }
    return NULL;
}

/* present thread, once per presented frame: take a finished picture, ask for the next one; returns what to mix into gen */
static uint64_t opt_bg_step(int open, uint64_t hash) {
    g_bg_live = 1;
    g_opt_hash = hash;
    if (atomic_load(&g_bg_state) == 2) {
        uint32_t *t = g_front.px; g_front.px = g_back.px; g_back.px = t;
        g_front.hash = g_back.hash;
        g_bg_serial++;
        atomic_store(&g_bg_state, 0);
    }
    if (!open) { g_front_ok = 0; return 0; }
    if (g_front_ok && g_front.hash != hash && atomic_load(&g_bg_state) == 0) {
        if (!g_bg_started) {
            if (pthread_create(&g_bg_th, NULL, opt_worker, NULL) != 0) { g_front_ok = 0; return g_bg_serial; }   /* drawn in place */
            g_bg_started = 1;
        }
        g_back.hash = hash;
        pthread_mutex_lock(&g_bg_mu);
        atomic_store(&g_bg_state, 1);
        pthread_cond_signal(&g_bg_cv);
        pthread_mutex_unlock(&g_bg_mu);
    }
    return g_bg_serial;
}

/* Before the shell unloads the game's library (restart from the menu): the worker must not outlive its code. The present
 * thread has stopped by then. */
void es_exit_shutdown(void) {
    if (g_bg_started) {
        pthread_mutex_lock(&g_bg_mu);
        atomic_store(&g_bg_quit, 1);
        pthread_cond_signal(&g_bg_cv);
        pthread_mutex_unlock(&g_bg_mu);
        pthread_join(g_bg_th, NULL);
        g_bg_started = 0;
    }
    free(g_front.px); free(g_back.px);
    g_front.px = g_back.px = NULL;
    g_bg_w = g_bg_h = g_front_ok = 0;
}

/* The worker's picture is the whole screen. */
static void opt_overlay(uint32_t *px, int w, int h) {
    const int sized = w == g_bg_w && h == g_bg_h;
    if (!g_bg_live || !g_front_ok || !sized) {
        if (!g_bg_live || atomic_load(&g_bg_state) == 1) { draw_options(px, w, h); return; }
        if (!sized) {
            free(g_front.px); free(g_back.px);
            g_front.px = malloc((size_t)w * (size_t)h * 4u); g_back.px = malloc((size_t)w * (size_t)h * 4u);
            g_bg_w = g_bg_h = 0;
            if (!g_front.px || !g_back.px) { draw_options(px, w, h); return; }
            g_bg_w = w; g_bg_h = h;
        }
        draw_options(g_front.px, w, h);
        g_front.hash = g_opt_hash; g_front_ok = 1;
        atomic_store(&g_bg_state, 0);                  /* a finished back buffer is older than this */
    }
    memcpy(px, g_front.px, (size_t)w * (size_t)h * 4u);
}

/* "0.4" for 0.4.0, "0.3.1" for 0.3.1: the CMake project() version without a trailing ".0" (the glyphs are the speed label's) */
const char *es_version_short(void) {
    static char v[16];
    snprintf(v, sizeof v, "%s", EMOTIONALSENSE_VERSION);
    size_t n = strlen(v);
    if (n > 2 && !strcmp(v + n - 2, ".0")) v[n - 2] = 0;
    return v;
}


static void fill_rrect(uint32_t *px, int w, int h, float cx, float cy, float hx, float hy, float r, unsigned rgb, float alpha) {
    for (int y = (int)(cy - hy) - 1; y <= (int)(cy + hy) + 1; y++)
        for (int x = (int)(cx - hx) - 1; x <= (int)(cx + hx) + 1; x++) {
            if (x < 0 || y < 0 || x >= w || y >= h) continue;
            float c = clampf(0.5f - sd_rrect((float)x + 0.5f - cx, (float)y + 0.5f - cy, hx, hy, r), 0.0f, 1.0f);
            put(px, w, x, y, (float)(rgb >> 16 & 255), (float)(rgb >> 8 & 255), (float)(rgb & 255), c * alpha);
        }
}

static void ring_rrect_a(uint32_t *px, int w, int h, float cx, float cy, float hx, float hy, float r, float t, unsigned rgb, float alpha) {
    for (int y = (int)(cy - hy) - 2; y <= (int)(cy + hy) + 2; y++)
        for (int x = (int)(cx - hx) - 2; x <= (int)(cx + hx) + 2; x++) {
            if (x < 0 || y < 0 || x >= w || y >= h) continue;
            float d = sd_rrect((float)x + 0.5f - cx, (float)y + 0.5f - cy, hx, hy, r);
            float c = clampf(0.5f - (fabsf(d + t * 0.5f) - t * 0.5f), 0.0f, 1.0f);
            put(px, w, x, y, (float)(rgb >> 16 & 255), (float)(rgb >> 8 & 255), (float)(rgb & 255), c * alpha);
        }
}
static void ring_rrect(uint32_t *px, int w, int h, float cx, float cy, float hx, float hy, float r, float t, unsigned rgb) {
    ring_rrect_a(px, w, h, cx, cy, hx, hy, r, t, rgb, 1.0f);
}


/* draws the symbol with its left edge at x, vertically centred on cy; returns its width in pixels */
static float draw_select_symbol(uint32_t *px, int w, int h, float x, float cy, float S) {
    const int style = djmax_button_effective_style();
    if (style == 2 || style == 3 || style == 4) {          /* a dark disc, 9 units across */
        const float r = 4.6f * S, cx = x + r;
        fill_rrect(px, w, h, cx, cy, r, r, r, 0x303030, 1.0f);
        ring_rrect(px, w, h, cx, cy, r, r, r, 0.6f * S, 0xB0B0B0);
        if (style == 4) fill_rrect(px, w, h, cx, cy, 2.0f * S, 0.45f * S, 0.2f * S, 0xFFFFFF, 1.0f);
        else {                                              /* View: two overlapping squares */
            ring_rrect(px, w, h, cx - 0.9f * S, cy + 0.9f * S, 1.5f * S, 1.5f * S, 0.2f * S, 0.55f * S, 0xFFFFFF);
            ring_rrect(px, w, h, cx + 0.9f * S, cy - 0.9f * S, 1.5f * S, 1.5f * S, 0.2f * S, 0.55f * S, 0xFFFFFF);
        }
        return 2.0f * r;
    }
    const es_exit_text *t = opt_text(style == 5 ? ES_OPT_HINT_BKSP : ES_OPT_HINT_SELECT);   /* the pill: dark grey, the word (or the key) on it */
    const float tw = t ? (float)t->w * S * 0.5f : 24.0f * S, pw = tw + 5.0f * S;
    fill_rrect(px, w, h, x + pw * 0.5f, cy, pw * 0.5f, 4.5f * S, 4.5f * S, 0x585858, 1.0f);
    ring_rrect(px, w, h, x + pw * 0.5f, cy, pw * 0.5f, 4.5f * S, 4.5f * S, 0.5f * S, 0xB0B0B0);
    if (t) draw_text(px, w, h, t, x + pw * 0.5f, cy, S, 0xFFFFFF, 1.0f);
    return pw;
}

static void draw_hint(uint32_t *px, int w, int h) {
    float s = (float)w / 480.0f;
    if (s < 1.0f) s = 1.0f;
    const float cy = 20.5f * s;
    float x = 6.0f * s;
    const es_exit_text *a = opt_text(ES_OPT_HINT_PRE), *b = opt_text(ES_OPT_HINT_POST);
    for (int pass = 0; pass < 2; pass++) {        /* 0: a dark shadow one pixel down-right, 1: the hint */
        const float o = pass ? 0.0f : (s > 1.0f ? s * 0.6f : 1.0f);
        const unsigned col = pass ? 0xFFFFFF : 0x000000;
        float px_ = x + o;
        if (a && a->w > 2) { draw_text_left(px, w, h, a, px_, cy + o, s, col, pass ? 0.95f : 0.8f); px_ += (float)a->w * s * 0.5f + 2.0f * s; }
        if (pass) px_ += draw_select_symbol(px, w, h, px_, cy, s) + 0.0f;
        else px_ += 0;
        if (!pass) {                              /* the shadow needs the symbol's width too */
            const int st = djmax_button_effective_style();
            const es_exit_text *t = opt_text(st == 5 ? ES_OPT_HINT_BKSP : ES_OPT_HINT_SELECT);
            px_ += (st >= 2 && st <= 4) ? 9.2f * s : (t ? (float)t->w * s * 0.5f : 24.0f * s) + 5.0f * s;
        }
        if (b) draw_text_left(px, w, h, b, px_ + 2.0f * s, cy + o, s, col, pass ? 0.95f : 0.8f);
    }
}

static void draw_version(uint32_t *px, int w, int h) {
    float s = (float)w / 480.0f;
    if (s < 1.0f) s = 1.0f;
    const float k = (8.0f * s) / (float)es_speed_digit_h;      /* 8 units tall digits, 6 units from the corner */
    float pen = 6.0f * s;
    const float oy = 5.0f * s;
    const int r = s > 1.0f ? (int)(s + 0.5f) : 1;
    for (int pass = 0; pass < 2; pass++) {           /* 0: the dark outline, 1: the white digits */
        pen = 6.0f * s;
        for (const char *c = es_version_short(); *c; c++) {
            const es_glyph *g = NULL;
            for (int i = 0; i < ES_SPEED_NGLYPHS; i++) if (es_speed_glyphs[i].ch == *c) g = &es_speed_glyphs[i];
            if (!g) continue;
            const float gx = pen + (float)g->xoff * k, gy = oy + (float)(g->yoff - 27) * k;
            const int rr = pass ? 0 : r;
            for (int y = (int)gy - 1 - rr; y < (int)(gy + (float)g->h * k) + 2 + rr; y++)
                for (int x = (int)gx - 1 - rr; x < (int)(gx + (float)g->w * k) + 2 + rr; x++) {
                    if (x < 0 || y < 0 || x >= w || y >= h) continue;
                    float cov = 0;
                    for (int dy = -rr; dy <= rr; dy++)
                        for (int dx = -rr; dx <= rr; dx++) {
                            if (dx * dx + dy * dy > rr * rr) continue;
                            int sx = (int)(((float)(x + dx) + 0.5f - gx) / k), sy = (int)(((float)(y + dy) + 0.5f - gy) / k);
                            if (sx >= 0 && sy >= 0 && sx < g->w && sy < g->h) {
                                float c0 = (float)g->a[sy * g->w + sx] / 255.0f;
                                if (c0 > cov) cov = c0;
                            }
                        }
                    if (pass == 0) put(px, w, x, y, 0, 0, 0, cov * 0.9f);
                    else put(px, w, x, y, 255, 255, 255, cov);
                }
            pen += (float)g->adv * k;
        }
    }
}

/* ---- the calibration (round 69, game/calib.c) ------------------------------------------------------------------------------- */
static void draw_centred(uint32_t *px, int w, int h, int id, float cx, float cy, float s, unsigned rgb) {
    const es_exit_text *t = opt_text(id);
    if (!t) return;
    const float fit = 440.0f * 2.0f / (float)t->w;
    draw_text(px, w, h, t, cx, cy, fit < 1.0f ? s * fit : s, rgb, 1.0f);
}

/* text `id` from `x`, shrunk to fit `room` units */
static void draw_fit_left(uint32_t *px, int w, int h, int id, float x, float cy, float s, float room, unsigned rgb) {
    const es_exit_text *t = opt_text(id);
    if (!t) return;
    const float fit = room * s * 2.0f / (float)t->w;
    draw_text_left(px, w, h, t, x, cy, fit < s ? fit : s, rgb, 1.0f);
}

/* The picture of the button that does `what` (0 confirm, 1 cancel, 2 START, 3 SELECT) in the style in use: the keyboard's key
 * in a keycap, the controller's face button, or its START / SELECT. Left edge at x, centred on cy; returns its width. `draw` 0 only
 * measures. */
static float draw_button(uint32_t *px, int w, int h, int what, float x, float cy, float s, int draw) {
    const int style = djmax_button_effective_style();
    const float r = 6.5f * s;
    const char *word = NULL;
    if (style == 5) word = what == 0 || what == 2 ? "Enter" : "Esc";                 /* the fixed keys of the menus */
    else if (what >= 2 && style == 1) word = what == 2 ? "START" : "SELECT";        /* the PSP's pills */
    if (word) {
        const float tw = draw_ascii(px, w, h, word, 0, cy, s * 0.85f, 0xFFFFFF, 1.0f, 0), bw = tw + 8.0f * s;
        if (draw) {
            fill_rrect(px, w, h, x + bw * 0.5f, cy, bw * 0.5f, r, style == 5 ? 2.5f * s : r, 0x505050, 1.0f);
            ring_rrect(px, w, h, x + bw * 0.5f, cy, bw * 0.5f, r, style == 5 ? 2.5f * s : r, 0.7f * s, 0xC0C0C0);
            draw_ascii(px, w, h, word, x + 4.0f * s, cy, s * 0.85f, 0xFFFFFF, 1.0f, 1);
        }
        return bw;
    }
    if (!draw) return 2.0f * r;
    const float cx = x + r;
    fill_rrect(px, w, h, cx, cy, r, r, r, 0x383838, 1.0f);
    ring_rrect(px, w, h, cx, cy, r, r, r, 0.7f * s, 0xC0C0C0);
    if (what == 3 && style == 4) fill_rrect(px, w, h, cx, cy, 3.0f * s, 0.7f * s, 0.3f * s, 0xFFFFFF, 1.0f);            /* Switch - */
    else if (what == 2 && style == 4) {                                                                               /* Switch + */
        fill_rrect(px, w, h, cx, cy, 3.0f * s, 0.7f * s, 0.3f * s, 0xFFFFFF, 1.0f);
        fill_rrect(px, w, h, cx, cy, 0.7f * s, 3.0f * s, 0.3f * s, 0xFFFFFF, 1.0f);
    } else if (what == 2) {                                                                                           /* Menu */
        for (int i = -1; i <= 1; i++) fill_rrect(px, w, h, cx, cy + 2.2f * s * (float)i, 3.0f * s, 0.55f * s, 0.3f * s, 0xFFFFFF, 1.0f);
    } else if (what == 3) {                                                                                           /* View */
        ring_rrect(px, w, h, cx - 1.2f * s, cy + 1.2f * s, 2.2f * s, 2.2f * s, 0.3f * s, 0.8f * s, 0xFFFFFF);
        ring_rrect(px, w, h, cx + 1.2f * s, cy - 1.2f * s, 2.2f * s, 2.2f * s, 0.3f * s, 0.8f * s, 0xFFFFFF);
    } else {
        const bs_look l = djmax_button_for_action(what == 0);
        if (l.letter) {
            const char letter[2] = { l.letter == 'x' ? 'X' : l.letter, 0 };
            const float tw = draw_ascii(px, w, h, letter, 0, cy, s, l.rgb, 1.0f, 0);
            draw_ascii(px, w, h, letter, cx - tw * 0.5f, cy, s, l.rgb, 1.0f, 1);
        } else if (l.shows == 'o') ring_rrect(px, w, h, cx, cy, 3.6f * s, 3.6f * s, 3.6f * s, 1.3f * s, 0xE8453C);
        else for (int y = (int)(cy - r); y <= (int)(cy + r); y++)                                                     /* the PSP's cross */
            for (int xx = (int)(cx - r); xx <= (int)(cx + r); xx++) {
                const float dx = (float)xx + 0.5f - cx, dy = (float)y + 0.5f - cy;
                const float d = fminf(fabsf(dx - dy), fabsf(dx + dy)) * 0.7071f;
                if (xx < 0 || y < 0 || xx >= w || y >= h || fabsf(dx) > 3.4f * s || fabsf(dy) > 3.4f * s) continue;
                const float c = fminf(fmaxf(0.65f * s + 0.5f - d, 0.0f), 1.0f);
                if (c > 0.0f) put(px, w, xx, y, 124.0f, 178.0f, 232.0f, c);
            }
    }
    return 2.0f * r;
}

/* a button's picture and what it does; returns the width of the two. `draw` 0 only measures. */
static float draw_button_text(uint32_t *px, int w, int h, int what, int id, float x, float cy, float s, int draw) {
    const es_exit_text *t = opt_text(id);
    const float bw = draw_button(px, w, h, what, x, cy, s, draw), gap = 4.0f * s;
    if (t && draw) draw_text_left(px, w, h, t, x + bw + gap, cy, s, 0xB0B0B0, 1.0f);
    return bw + (t ? gap + (float)t->w * s * 0.5f : 0.0f);
}

/* the menu and the result screen, rows at ES_CAL_ROW_Y (es_exit_touch hits the same places) */
static void draw_calib_screen(uint32_t *px, int w, int h, const es_calib_view *v, float s) {
    static const int hub[ES_CAL_ROWS] = { ES_OPT_CAL_FULL, ES_OPT_CAL_ONLY_AUDIO, ES_OPT_CAL_ONLY_VIDEO, ES_OPT_CAL_TRY, ES_OPT_CAL_ZERO, ES_OPT_CAL_EXIT };
    static const int res[ES_CAL_ROWS] = { ES_OPT_CAL_AUDIO, ES_OPT_CAL_VIDEO, ES_OPT_CAL_AGAIN, ES_OPT_CAL_MENU, ES_OPT_CAL_SAVE, ES_OPT_CAL_DISCARD };
    const int result = v->state == ES_CAL_RESULT;
    const float u = (float)w / 480.0f, uy = (float)h / 272.0f, cx = (float)w * 0.5f;
    char num[32];
    fill_rrect(px, w, h, cx, 138.0f * uy, 212.0f * u, 124.0f * uy, 6.0f * s, 0xE08A00, 1.0f);
    fill_rrect(px, w, h, cx, 138.0f * uy, 210.0f * u, 122.0f * uy, 5.0f * s, 0x000000, 1.0f);
    draw_centred(px, w, h, result ? ES_OPT_CAL_RESULT : ES_OPT_CAL_TITLE, cx, 30.0f * uy, s, 0xE08A00);
    if (!result) {
        snprintf(num, sizeof num, "%+d ms", v->audio_ms);
        draw_fit_left(px, w, h, ES_OPT_CAL_AUDIO, 80.0f * u, 54.0f * uy, s, 70.0f, 0xB0B0B0);
        draw_ascii(px, w, h, num, 160.0f * u, 54.0f * uy, s, 0xFFFFFF, 1.0f, 1);
        snprintf(num, sizeof num, "%+d ms", v->video_ms);
        draw_fit_left(px, w, h, ES_OPT_CAL_VIDEO, 260.0f * u, 54.0f * uy, s, 70.0f, 0xB0B0B0);
        draw_ascii(px, w, h, num, 340.0f * u, 54.0f * uy, s, 0xFFFFFF, 1.0f, 1);
    }
    for (int i = 0; i < ES_CAL_ROWS; i++) {
        const float y = ES_CAL_ROW_Y(i) * uy;
        if (v->row == i) fill_rrect(px, w, h, cx, y, 196.0f * u, 10.0f * uy, 4.0f * s, 0x6A4200, 1.0f);
        draw_fit_left(px, w, h, result ? res[i] : hub[i], 56.0f * u, y, s, result && i <= ES_CAL_RES_VIDEO ? 180.0f : 370.0f, 0xFFFFFF);
        if (!result || i > ES_CAL_RES_VIDEO) continue;
        const int measured = (i == ES_CAL_RES_AUDIO ? v->has_audio : v->has_video) == ES_CAL_MEASURED;
        static const struct { const char *s; float x; } step[4] = { { "-5", ES_CAL_X_M5 }, { "-1", ES_CAL_X_M1 }, { "+1", ES_CAL_X_P1 }, { "+5", ES_CAL_X_P5 } };
        for (int k = 0; k < 4; k++)
            draw_ascii(px, w, h, step[k].s, step[k].x * u - draw_ascii(px, w, h, step[k].s, 0, 0, s, 0, 0, 0) * 0.5f, y, s, 0xB0B0B0, 1.0f, 1);
        snprintf(num, sizeof num, "%+d ms", i == ES_CAL_RES_AUDIO ? v->audio_ms : v->video_ms);
        draw_ascii(px, w, h, num, ES_CAL_X_VALUE * u - draw_ascii(px, w, h, num, 0, 0, s, 0, 0, 0) * 0.5f, y, s,
                   measured ? 0xFFFFFF : 0x808080, 1.0f, 1);
    }
    if (!result) return;
    if (v->test_taps) snprintf(num, sizeof num, "%+d ms (%d)", v->test_err, v->test_taps);
    else snprintf(num, sizeof num, "-");
    draw_fit_left(px, w, h, ES_OPT_CAL_ERROR, 56.0f * u, 214.0f * uy, s, 250.0f, 0xB0B0B0);
    draw_ascii(px, w, h, num, 320.0f * u, 214.0f * uy, s, 0xFFFFFF, 1.0f, 1);
    if (v->has_audio == ES_CAL_TOO_FEW || v->has_video == ES_CAL_TOO_FEW) draw_centred(px, w, h, ES_OPT_CAL_FEW, cx, 232.0f * uy, s, 0xB0B0B0);
    draw_centred(px, w, h, ES_OPT_CAL_ADJUST, cx, 250.0f * uy, s, 0x909090);
}

static void draw_calib(uint32_t *px, int w, int h) {
    es_calib_view v;
    es_calib_get_view(&v);
    float s = (float)w / 480.0f;
    if (s < 1.0f) s = 1.0f;
    const float cx = (float)w * 0.5f, cy = (float)h * 0.5f;
    const int title = v.stage == ES_CAL_AUDIO ? ES_OPT_CAL_AUDIO : v.stage == ES_CAL_VIDEO ? ES_OPT_CAL_VIDEO : ES_OPT_CAL_TEST;
    char num[32];
    if (v.state == ES_CAL_HUB || v.state == ES_CAL_RESULT) { draw_calib_screen(px, w, h, &v, s); return; }
    if (v.state == ES_CAL_LOADING || v.state == ES_CAL_RUNNING) {     /* a small box in the top left: the lanes stay clear */
        const float x = 8.0f * s, y = 8.0f * s, bw = 150.0f * s, bh = 68.0f * s;
        fill_rrect(px, w, h, x + bw * 0.5f, y + bh * 0.5f, bw * 0.5f, bh * 0.5f, 5.0f * s, 0x101010, 0.9f);
        draw_fit_left(px, w, h, title, x + 6.0f * s, y + 11.0f * s, s, 138.0f, 0xFFFFFF);
        if (v.stage != ES_CAL_TEST) {
            snprintf(num, sizeof num, "%d/%d", v.done, v.total);
            draw_ascii(px, w, h, num, x + 6.0f * s, y + 27.0f * s, s, 0xE08A00, 1.0f, 1);
        }
        draw_button_text(px, w, h, 2, ES_OPT_CAL_STOP, x + 6.0f * s, y + 40.0f * s, s, 1);
        draw_button_text(px, w, h, 3, ES_OPT_CAL_DROP, x + 6.0f * s, y + 56.0f * s, s, 1);
        return;
    }
    fill_rrect(px, w, h, cx, cy, 232.0f * s, 82.0f * s, 6.0f * s, 0xE08A00, 1.0f);
    fill_rrect(px, w, h, cx, cy, 230.0f * s, 80.0f * s, 5.0f * s, 0x000000, 1.0f);
    if (v.state == ES_CAL_LEAVING) { draw_centred(px, w, h, title, cx, cy, s, 0xFFFFFF); return; }
    draw_centred(px, w, h, title, cx, cy - 48.0f * s, s, 0xE08A00);
    draw_centred(px, w, h, v.stage == ES_CAL_AUDIO ? (djmax_button_effective_style() == 5 ? ES_OPT_CAL_HOW_AUDIO_KB : ES_OPT_CAL_HOW_AUDIO) : v.stage == ES_CAL_VIDEO ? (djmax_button_effective_style() == 5 ? ES_OPT_CAL_HOW_VIDEO_KB : ES_OPT_CAL_HOW_VIDEO) : ES_OPT_CAL_HOW_TEST,
                 cx, cy - 8.0f * s, s, 0xFFFFFF);
    const float gap = 18.0f * s;
    const float go = draw_button_text(px, w, h, 0, ES_OPT_CAL_GO, 0, 0, s, 0), back = draw_button_text(px, w, h, 1, ES_OPT_CAL_BACK, 0, 0, s, 0);
    const float left = cx - (go + gap + back) * 0.5f;
    draw_button_text(px, w, h, 0, ES_OPT_CAL_GO, left, cy + 48.0f * s, s, 1);
    draw_button_text(px, w, h, 1, ES_OPT_CAL_BACK, left + go + gap, cy + 48.0f * s, s, 1);
}

/* ---- the texture upscaler (round 64): the scene out to the launcher, its progress in as a toast ------------------------------
 * <EMOTIONALSENSE_TEX_QUEUE>/.scene says "play" while a match is on (scene 3) and "out" otherwise, written only when that
 * changes (temp file + rename): the launcher upscales only outside a match. <queue>/.status ("run <n> <seq>", "done <n> <seq>",
 * "idle 0 <seq>") is read at most once a second and never during a match; a small box in the bottom right corner fades in
 * when a batch starts ("run") and once per "done" <seq>, stays 3 seconds and fades out. The box takes no input, never covers a dialog, and has a generation of
 * its own (es_exit_overlay_gen), so it costs nothing while it stands still. */
#include <stdio.h>
#ifdef _WIN32
#  include <windows.h>
#endif
static char g_tq_dir[1100];
static int g_scene_play = -1;                    /* what .scene holds: 1 play, 0 out, -1 nothing written yet */
static atomic_int g_toast_kind, g_toast_n;       /* 0 none, 1 run, 2 done; the count shown */
static unsigned g_toast_seen;                    /* the last "done" sequence number shown */
static unsigned long long g_status_vb;
static _Atomic unsigned long long g_toast_start; /* the vblank the box appeared (fade in, 3 s, fade out) */
enum { TOAST_IN = 15, TOAST_HOLD = 180, TOAST_OUT = 30 };

static void tq_write_atomic(const char *name, const char *text) {
    char path[1200], tmp[1210];
    snprintf(path, sizeof path, "%s/%s", g_tq_dir, name);
    snprintf(tmp, sizeof tmp, "%s.part", path);
    FILE *f = fopen(tmp, "wb");
    if (!f) return;
    fputs(text, f);
    fclose(f);
#ifdef _WIN32
    MoveFileExA(tmp, path, MOVEFILE_REPLACE_EXISTING);
#else
    if (rename(tmp, path) != 0) remove(tmp);
#endif
}

/* once a frame, from the host's tick */
void es_tex_tick(void) {
    static int inited;
    if (!inited) {
        inited = 1;
        const char *q = getenv("EMOTIONALSENSE_TEX_QUEUE");
        if (q && *q) snprintf(g_tq_dir, sizeof g_tq_dir, "%s", q);
    }
    if (!g_tq_dir[0]) return;
    const int play = psp_scene_now() == 3;
    const unsigned long long vb = psp_display_vblanks();
    if (play != g_scene_play) {
        g_scene_play = play;
        tq_write_atomic(".scene", play ? "play\n" : "out\n");
        psp_log("texqueue: scene %s at vblank %llu\n", play ? "play" : "out", vb);
    }
    if (play) { atomic_store(&g_toast_kind, 0); return; }
    if (g_status_vb && vb - g_status_vb < 60) return;      /* once a second */
    g_status_vb = vb ? vb : 1;
    char path[1200], st[16] = "";
    int n = 0;
    unsigned seq = 0;
    snprintf(path, sizeof path, "%s/.status", g_tq_dir);
    FILE *f = fopen(path, "rb");
    if (!f) { if (atomic_load(&g_toast_kind) == 1) atomic_store(&g_toast_kind, 0); return; }
    const int ok = fscanf(f, "%15s %d %u", st, &n, &seq) == 3;
    fclose(f);
    if (!ok) return;
    if (!strcmp(st, "run")) {
        if (atomic_load(&g_toast_kind) != 1) atomic_store(&g_toast_start, vb);
        atomic_store(&g_toast_n, n);
        atomic_store(&g_toast_kind, 1);
    }
    else if (!strcmp(st, "done")) {
        if (seq != g_toast_seen) { g_toast_seen = seq; atomic_store(&g_toast_start, vb); atomic_store(&g_toast_n, n); atomic_store(&g_toast_kind, 2); }
    } else if (atomic_load(&g_toast_kind) == 1) atomic_store(&g_toast_kind, 0);
}

/* the box's opacity now: 0 to 1 over TOAST_IN vblanks, 1 for TOAST_HOLD, back to 0 over TOAST_OUT; 0 when nothing to show */
static float toast_alpha(void) {
    if (g_scene_play != 0 || atomic_load(&g_toast_kind) == 0) return 0.0f;
    const unsigned long long t = psp_display_vblanks() - atomic_load(&g_toast_start);
    if (t < TOAST_IN) return (float)(t + 1) / TOAST_IN;
    if (t < TOAST_IN + TOAST_HOLD) return 1.0f;
    if (t < TOAST_IN + TOAST_HOLD + TOAST_OUT) return (float)(TOAST_IN + TOAST_HOLD + TOAST_OUT - t) / TOAST_OUT;
    return 0.0f;
}

static void draw_toast(uint32_t *px, int w, int h, float a) {
    float s = (float)w / 480.0f;
    if (s < 1.0f) s = 1.0f;
    const int kind = atomic_load(&g_toast_kind);
    const es_exit_text *t = opt_text(kind == 2 ? ES_OPT_TOAST_DONE : ES_OPT_TOAST_RUN);
    if (!t) return;
    char num[16];
    snprintf(num, sizeof num, " (%d)", atomic_load(&g_toast_n));
    const float tw = (float)t->w * s * 0.5f, nw = draw_ascii(px, w, h, num, 0, 0, s, 0xFFFFFF, a, 0);
    const float bw = tw + nw + 14.0f * s, bh = 15.0f * s;
    const float cx = (float)w - 8.0f * s - bw * 0.5f, cy = (float)h - 8.0f * s - bh * 0.5f;
    fill_rrect(px, w, h, cx, cy, bw * 0.5f, bh * 0.5f, 5.0f * s, 0x202020, 0.88f * a);
    ring_rrect_a(px, w, h, cx, cy, bw * 0.5f, bh * 0.5f, 5.0f * s, 0.8f * s, 0xE08A00, a);
    const float x0 = cx - bw * 0.5f + 7.0f * s;
    draw_text_left(px, w, h, t, x0, cy, s, 0xFFFFFF, a);
    draw_ascii(px, w, h, num, x0 + tw, cy, s, 0xE0E0E0, a, 1);
}


/* The overlay: called by the present thread. Returns 1 when it drew. */
/* The dialog is on screen (it dims the whole frame). */
int es_exit_is_open(void) { return atomic_load(&g_open) || atomic_load(&g_opt_open) || atomic_load(&g_over); }

/* the black over the game while its OPTION is there or on the way: a short fade in, then solid */
static float over_alpha(void) {
    const int o = atomic_load(&g_over);
    if (o != OVER_ENTER) return o ? 1.0f : 0.0f;
    const float a = (float)((uint32_t)psp_display_vblanks() - atomic_load(&g_over_vb) + 1) / 4.0f;
    return a > 1.0f ? 1.0f : a;
}

/* A number that changes whenever what es_exit_overlay draws changes (psp_window_set_overlay_gen): a hash of every
 * variable the drawing reads, so no change of state can be forgotten. Never 0. */
static uint64_t gen_mix(uint64_t h, uint64_t v) { return (h ^ v) * 1099511628211ull; }
uint64_t es_exit_overlay_gen(void) {
    uint64_t h = 14695981039346656037ull;
    const int opt = atomic_load(&g_opt_open), open = atomic_load(&g_open), title = atomic_load(&g_on_title);
    h = gen_mix(h, (uint64_t)atomic_load(&g_over) | (uint64_t)(over_alpha() * 255.0f) << 8);
    h = gen_mix(h, (uint64_t)opt | (uint64_t)open << 1 | (uint64_t)title << 2 | (uint64_t)g_lang << 4);
    if (es_calib_active()) {             /* draw_calib reads nothing but the view */
        es_calib_view v;
        memset(&v, 0, sizeof v);
        es_calib_get_view(&v);
        for (size_t i = 0; i < sizeof v; i++) h = gen_mix(h, ((const unsigned char *)&v)[i]);
    }
    if (opt) {
        h = gen_mix(h, (uint64_t)g_kb | (uint64_t)(g_kb_cap > 0) << 7 | (uint64_t)(g_kb_msg > 0) << 2 | (uint64_t)g_restart << 3 | (uint64_t)g_pack << 5 | (uint64_t)(g_pack_msg > 0) << 6);
        h = gen_mix(h, (uint64_t)g_col | (uint64_t)(unsigned)g_vsel << 2 | (uint64_t)djmax_button_effective_style() << 16);
        for (int i = 0; i < ES_SDBIN_N; i++) h = gen_mix(h, g_orig[i]);
        h = gen_mix(h, (uint64_t)(unsigned)g_opt_row | (uint64_t)(unsigned)g_opt_top << 16 | (uint64_t)(unsigned)g_cat << 32 | (uint64_t)(unsigned)g_kb_row << 40 | (uint64_t)(unsigned)g_kb_top << 52);
        h = gen_mix(h, (uint64_t)g_nvis | (uint64_t)g_ncats << 8 | (uint64_t)g_launcher_row << 16);
        for (int o = 0; o < ES_OPT_N; o++) h = gen_mix(h, (uint64_t)(unsigned)g_val[o]);
        if (g_kb)
            for (int i = 0; i < LIST_ACTIONS; i++) {
                char nm[64];
                list_value(ROW_ACTION(i), nm, sizeof nm);
                for (const char *c = nm; *c; c++) h = gen_mix(h, (unsigned char)*c);
                h = gen_mix(h, 0x100);
            }
    } else if (open) {
        h = gen_mix(h, (uint64_t)atomic_load(&g_sel) | (uint64_t)g_restart << 1);
    }
    if (title) h = gen_mix(h, (uint64_t)(unsigned)djmax_button_effective_style());
    const float ta = !opt && !open ? toast_alpha() : 0.0f;    /* each fade step is a new picture; the hold is one */
    if (ta > 0.0f) h = gen_mix(h, (uint64_t)atomic_load(&g_toast_kind) | (uint64_t)(unsigned)atomic_load(&g_toast_n) << 4 | (uint64_t)(ta * 255.0f) << 40);
    if (!es_calib_active()) {
        const uint64_t serial = opt_bg_step(opt, h);
        if (opt && g_front_ok) return gen_mix(1, serial) | 1u;   /* only the worker's picture shows: redraw when it changes */
    }
    return h | 1u;
}

int es_exit_overlay(uint32_t *px, int w, int h) {
    if (es_calib_active()) { draw_calib(px, w, h); return 1; }
    if (atomic_load(&g_opt_open)) { opt_overlay(px, w, h); return 1; }
    const float black = over_alpha();
    if (black > 0.0f) {
        for (int y = 0; y < h; y++)
            for (int x = 0; x < w; x++)
                if (black >= 1.0f) px[y * w + x] = 0xFF000000u;
                else put(px, w, x, y, 0.0f, 0.0f, 0.0f, black);
        if (!atomic_load(&g_open)) return 1;
    }
    if (!atomic_load(&g_open)) {
        int drew = 0;
        if (atomic_load(&g_on_title)) { draw_version(px, w, h); draw_hint(px, w, h); drew = 1; }
        const float ta = toast_alpha();
        if (ta > 0.0f) { draw_toast(px, w, h, ta); drew = 1; }
        return drew;
    }
    float s = (float)w / 480.0f;      /* not a whole number at the native resolution */
    if (s < 1.0f) s = 1.0f;
    const es_exit_text *tx = es_exit_texts[g_lang];
    const int sel = atomic_load(&g_sel);
    const float S = s;
    /* panel: 452 x 140 units, centred; outline 2 units */
    const float pw = 452.0f * S, ph = 140.0f * S, pcx = (float)w * 0.5f, pcy = (float)h * 0.5f;
    const float rr = 6.0f * S, ow = 2.0f * S;
    draw_panel(px, w, h, pcx, pcy, pw, ph, rr, ow);
    /* the question, white, in the upper part */
    if (g_restart == 4) {
        draw_text(px, w, h, opt_text(ES_OPT_MOVED_Q), pcx, pcy - ph * 0.5f + 45.0f * S, s, 0xFFFFFF, 1.0f);
        draw_text(px, w, h, opt_text(ES_OPT_MOVED_HINT), pcx, pcy - ph * 0.5f + 70.0f * S, s, 0x808080, 1.0f);
    } else if (g_restart) draw_text(px, w, h, opt_text(g_restart == 3 ? ES_OPT_APPLY_Q : g_restart == 2 ? ES_OPT_RESTORE_Q : ES_OPT_RESTART_Q), pcx, pcy - ph * 0.5f + 56.6f * S, s, 0xFFFFFF, 1.0f);
    else draw_text(px, w, h, &tx[0], pcx, pcy - ph * 0.5f + 56.6f * S, s, 0xFFFFFF, 1.0f);
    /* YES and NO: bars 90 x 25 units, 49 units either side of the centre */
    for (int k = 0; k < (g_restart == 4 ? 1 : 2); k++) {
        const float cx = pcx + (g_restart == 4 ? 0.0f : k == 0 ? -49.0f : 49.0f) * S, cy = pcy - ph * 0.5f + 111.5f * S;
        const es_exit_text *bt = g_restart == 4 ? opt_text(ES_OPT_MOVED_OK) : g_restart == 3 ? opt_text(k == 0 ? ES_OPT_BTN_RESTART : ES_OPT_BTN_CANCEL) : &tx[1 + k];
        if (sel == k || g_restart == 4) {
            const float bw = 90.0f * S, bh = 25.0f * S;
            for (int y = (int)(cy - bh * 0.5f); y < (int)(cy + bh * 0.5f); y++)
                for (int x = (int)(cx - bw * 0.5f); x < (int)(cx + bw * 0.5f); x++) {
                    if (x < 0 || y < 0 || x >= w || y >= h) continue;
                    float u = ((float)x + 0.5f - (cx - bw * 0.5f)) / bw;      /* 0..1 along the bar */
                    float fade = clampf((u - 0.74f) / 0.26f, 0.0f, 1.0f);    /* the right end darkens to brown */
                    float edge = clampf((0.05f - u) / 0.05f, 0.0f, 1.0f) * 0.35f;
                    float m = fade * fade * (3 - 2 * fade);
                    put(px, w, x, y, 255.0f - 145.0f * m - 60.0f * edge, 154.0f - 70.0f * m - 40.0f * edge, 0.0f, 1.0f);
                }
            draw_text(px, w, h, bt, cx, cy, s, 0xFFFFFF, 1.0f);
        } else {
            draw_text(px, w, h, bt, cx, cy, s, 0x808080, 1.0f);
        }
    }
    return 1;
}

void es_exit_init(int confirm_cross) {
    g_lang = pick_lang();
    g_confirm_cross = confirm_cross != 0;
    {   const char *e = getenv("EMOTIONALSENSE_EXIT_DIALOG");
        if (e && !strcmp(e, "0")) g_enabled = 0; }
    opt_build();
    psp_out("version on the title: %s\n", es_version_short());
    psp_out("exit dialog: %s, language %s\n", g_enabled ? "on" : "off", es_exit_lang_codes[g_lang]);
    psp_ctrl_set_filter(es_exit_filter);
    psp_window_set_overlay(es_exit_overlay);
}
