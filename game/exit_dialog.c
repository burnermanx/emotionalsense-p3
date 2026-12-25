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

#include "calib.h"
#include <SDL_stdinc.h>
#include "exit_text.h"
#include "lane.h"
#include "opt_json.h"
#include "opt_text.h"
#include "button_style.h"
bs_look djmax_button_for_action(int confirm);   /* buttons.c */
#include "speed_glyphs.h"
#include "version.h"
#include "psprecomp/log.h"

#define PAD_SELECT 0x0001u
#define PAD_UP     0x0010u
#define PAD_RIGHT  0x0020u
#define PAD_DOWN   0x0040u
#define PAD_LEFT   0x0080u
#define PAD_LT     0x0100u       /* L and R switch the tab of the options dialog (round 55) */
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


/* ---- the options dialog (round 50): SELECT on the title ----------------------------------------------------------
 * Rows from es_opt_defs (opt_text.c, generated from the launcher's locales). Up/down pick a row, left/right change its
 * value, SELECT, the cancel button or Esc close. Each change is written to <root>/launcher.json at once (the launcher
 * sees it) and applied if the option is live; the others show a note that they need a restart. The game reads
 * nothing while it is open, like the exit dialog. */
extern int djmax_button_style;           /* buttons.c: the one live option so far (docs/options-dialog.md) */

static atomic_int g_opt_open;
static int g_opt_row, g_opt_top;         /* selected row; first visible row (indexes into g_vis) */
static int g_kb;                         /* the list open (below): 1 keyboard, 2 controller */
static int g_launcher_row;               /* two more rows at the end: "Restart the game" and "Open the launcher" (only when a launcher started the game) */
int es_exit_code;                        /* the process exit code the host leaves with (0, or ES_EXIT_OPEN_LAUNCHER) */
#define ES_EXIT_OPEN_LAUNCHER 75         /* = launcher/es_main.py GAME_EXIT_OPEN_LAUNCHER */
#define ES_EXIT_RESTART 76               /* = launcher/es_main.py GAME_EXIT_RESTART */
static int g_restart;                    /* the confirmation box on screen is not the exit one (opened from the options): 1 "Restart the game?", 2 "Restore defaults?", 3 "Restart to apply the changes?" */
int es_shell_mode;                       /* host.c: the game runs in a shell that restarts it on the exit code 76 */
static int g_vis[ES_OPT_N + 2], g_nvis;  /* the rows of the current tab: an option index, -1 "Keyboard", -2 "Controller" */
static int g_tabs[ES_OPT_NTABS], g_ntabs, g_tab;   /* the tabs this build has rows for (Android has fewer options), the current one */
static int g_val[ES_OPT_N];              /* current value index, -1 unknown */
static int g_run[ES_OPT_N], g_run_init;  /* the values this run of the game started with (the first open of the menu) */
static int g_pack;                       /* the AI texture pack is built (<root>/textures/.es-complete), read when the dialog opens */
static int g_pack_msg;                   /* frames left of the "build it in the launcher" note after trying to turn the pack on */
static const char *g_seed[ES_OPT_N];     /* what the host was started with, per option */
static char g_root[1100];                /* where launcher.json is */
#define OPT_ROWS 9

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

/* the rows of tab t, in the launcher's order (the generator gives each option its place in OPTION_TABS; "Keyboard" has one too,
 * "Controller" comes right after it) */
static int opt_tab_rows(int t, int *out) {
    int n = 0, pos[ES_OPT_N + 2];
    for (int o = -2; o < ES_OPT_N; o++) {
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
    return n;
}

static void opt_select_tab(int i) {
    g_tab = i; g_opt_row = 0; g_opt_top = 0;
    g_nvis = opt_tab_rows(g_tabs[i], g_vis);
}

static void opt_build(void) {
    { const char *e = getenv("EMOTIONALSENSE_LAUNCHER_BACK"); g_launcher_row = e && !strcmp(e, "1"); }
    int tmp[ES_OPT_N + 2];
    g_ntabs = 0;
    for (int t = 0; t < ES_OPT_NTABS; t++) if (opt_tab_rows(t, tmp)) g_tabs[g_ntabs++] = t;   /* a tab with nothing in this build is not shown */
    opt_select_tab(0);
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
    opt_select_tab(0); g_kb = 0;
    atomic_store(&g_opt_open, 1);
    psp_log("options: dialog opened at vblank %llu\n", (unsigned long long)psp_display_vblanks());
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

static int opt_rows(void) { return g_nvis + 2 * g_launcher_row; }   /* "Restart the game" and "Open the launcher" end every tab */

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

static void opt_change(int row, int dir) {
    if (row >= g_nvis || g_vis[row] < 0) return;      /* the keyboard and launcher rows have no value */
    const int o = g_vis[row], n = opt_nvals(o);
    if (es_opt_defs[o].kind == ES_OPT_K_ACT) return;
    if (es_opt_defs[o].kind == ES_OPT_K_NUM) {
        const es_opt_def *d = &es_opt_defs[o];
        /* to the next multiple of the step: a calibrated 57 goes to 55, so the arrows can reach 0 */
        const int s = d->str[2], b = g_val[o] - (dir < 0);
        int v = b - (b % s + s) % s + (dir > 0 ? s : 0);
        v = v < d->str[0] ? d->str[0] : v > d->str[1] ? d->str[1] : v;
        if (v != g_val[o]) opt_set(o, v);
        return;
    }
    if (es_opt_defs[o].kind == ES_OPT_K_PACK && !g_pack) {      /* nothing to turn on: the pack is built in the launcher */
        g_pack_msg = 150;
        psp_log("options: texpack: no pack built, it is built in the launcher\n");
        return;
    }
    int i = g_val[o] < 0 ? (dir > 0 ? 0 : n - 1) : (g_val[o] + dir + n) % n;
    while (opt_hidden(o, i)) i = (i + dir + n) % n;
    opt_set(o, i);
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

/* Is the game showing its title screen, and has it been for a moment? */
static int on_title(void) {
    if (psp_scene_now() != TITLE_SCENE) return 0;
    uint32_t app = psp_read32(SCENE_PTR);
    if (app < PSP_RAM_BASE || app >= PSP_RAM_BASE + 0x02000000u) return 0;
    uint32_t obj = psp_read32(app + 0);
    if (obj < PSP_RAM_BASE || obj >= PSP_RAM_BASE + 0x02000000u) return 0;
    return psp_read32(obj) == TITLE_CLASS && psp_read32(obj + TITLE_SUBSTATE) == 1;
}

static void open_dialog(void) {
    atomic_store(&g_sel, 1);        /* default: No */
    atomic_store(&g_open, 1);
    psp_log("exit: confirmation opened\n");
}

#ifdef __ANDROID__
/* ---- touch (Android, round 62) ----------------------------------------------------------------------------------
 * A tap in the dialogs arrives in 480x272 frame units (host.c, nativeHostDialogTap). It picks the row, tab or answer
 * the way the geometry below draws them, then asks for a button press the filter below ORs in for 3 reads: the dialog
 * runs its own keyboard logic on it (confirm, left/right, L/R), nothing else to keep in step. */
static atomic_uint g_synth;              /* buttons to add to the next reads */
static atomic_int g_synth_n;             /* how many reads are left */

static void synth(uint32_t b) { atomic_store(&g_synth, b); atomic_store(&g_synth_n, 3); }

/* 0 none, 1 the yes/no box (exit, restart), 2 the options (or its keyboard list) */
int es_exit_dialog_kind(void) { return atomic_load(&g_opt_open) ? 2 : atomic_load(&g_open) ? 1 : 0; }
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
    if (atomic_load(&g_opt_open)) {
        const float pw = 452.0f, ph = g_kb == 1 ? 262.0f : 218.0f, left = 240.0f - pw * 0.5f, top = 136.0f - ph * 0.5f;
        if (x < left || x > left + pw || y < top || y > top + ph) return;
        if (!g_kb && y < top + 28.0f) {                          /* the tab bar */
            if (g_ntabs > 1 && x < left + 28.0f) synth(PAD_LT);
            else if (g_ntabs > 1 && x > left + pw - 28.0f) synth(PAD_RT);
            else if (g_ntabs > 0) {
                int i = (int)((x - left - 28.0f) / ((pw - 56.0f) / (float)g_ntabs));
                if (i >= 0 && i < g_ntabs) { opt_select_tab(i); psp_log("options: tab %d (touch)\n", g_tabs[g_tab]); }
            }
            return;
        }
        const float row0 = top + (g_kb == 1 ? 80.0f : 36.0f), rh = 16.5f, colv = left + 330.0f;
        const int r = (int)((y - row0) / rh), nrows = g_kb ? KB_ROWS : opt_rows(), rtop = g_kb ? g_kb_top : g_opt_top;
        if (y < row0 || r < 0 || r >= OPT_ROWS || rtop + r >= nrows) return;
        if (g_kb) { g_kb_row = rtop + r; synth(PAD_CONFIRM); return; }
        g_opt_row = rtop + r;
        const int is_value = g_opt_row < g_nvis && g_vis[g_opt_row] >= 0 && es_opt_defs[g_vis[g_opt_row]].kind != ES_OPT_K_ACT;
        if (is_value && x >= colv - 12.0f && x < colv + 55.0f) synth(PAD_LEFT);          /* the left arrow and the half of the value next to it */
        else if (is_value && x >= colv + 55.0f) synth(PAD_RIGHT);
        else synth(PAD_CONFIRM);                                  /* the name: "Keyboard", "Restart", "Open the launcher" act; a value row only selects */
        return;
    }
    if (atomic_load(&g_open)) {                                   /* YES and NO: bars 90 x 25 at +-49 units, 111.5 below the panel's top */
        const float cy = 136.0f - 70.0f + 111.5f;
        if (y < cy - 14.0f || y > cy + 14.0f) return;
        for (int k = 0; k < 2; k++) {
            const float cx = 240.0f + (k == 0 ? -49.0f : 49.0f);
            if (x >= cx - 47.0f && x <= cx + 47.0f) { atomic_store(&g_sel, k); synth(PAD_CONFIRM); return; }
        }
    }
}
#endif

/* Called by psprecomp for every read of the pad; returns what the game sees. */
uint32_t es_exit_filter(uint32_t btns) {
    static int title_reads, prev_lr, prev_cancel, prev_dir, prev_confirm, prev_select, hold_mask;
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
    if (atomic_load(&g_opt_open)) {      /* the options dialog: the game sees nothing */
        if (g_pack_msg > 0) g_pack_msg--;
        int dir = (int)(btns & (PAD_UP | PAD_DOWN | PAD_LEFT | PAD_RIGHT));
        int nd = dir & ~prev_dir, sel = (btns & PAD_SELECT) != 0;
        const int lr = (int)(btns & (PAD_LT | PAD_RT)), nlr = lr & ~prev_lr;
        prev_lr = lr;
        if (nlr && g_ntabs > 1) {                       /* L / R: the previous / next tab (the keyboard's keys mapped to L and R too) */
            opt_select_tab((g_tab + ((nlr & PAD_RT) ? 1 : g_ntabs - 1)) % g_ntabs);
            psp_log("options: tab %d\n", g_tabs[g_tab]);
        }
        if (nd & PAD_UP) g_opt_row = (g_opt_row + opt_rows() - 1) % opt_rows();
        if (nd & PAD_DOWN) g_opt_row = (g_opt_row + 1) % opt_rows();
        if (nd & PAD_LEFT) opt_change(g_opt_row, -1);
        if (nd & PAD_RIGHT) opt_change(g_opt_row, 1);
        if (g_opt_row < g_nvis && g_vis[g_opt_row] < 0 && ((nd & PAD_RIGHT) || ((btns & PAD_CONFIRM) && !prev_confirm))) {   /* "Keyboard", "Controller" */
            g_kb = -g_vis[g_opt_row]; g_kb_row = 0; g_kb_top = 0; g_kb_cap = 0; g_kb_msg = 0; g_kb_wait = 1;
            psp_log("options: %s list opened\n", g_kb == 2 ? "controller" : "keyboard");
            prev_dir = dir; prev_confirm = 1;
            return 0;
        }
        if (g_opt_row < g_opt_top) g_opt_top = g_opt_row;
        if (g_opt_row >= g_opt_top + OPT_ROWS) g_opt_top = g_opt_row - OPT_ROWS + 1;
        const int cf = (btns & PAD_CONFIRM) && !prev_confirm;
        if (cf && g_launcher_row && g_opt_row == g_nvis) {     /* "Restart the game": the yes/no box first (the exit's own, with another question) */
            g_restart = 1;
            atomic_store(&g_opt_open, 0);
            open_dialog();
            prev_confirm = 1; prev_dir = dir; prev_select = sel;
            return 0;
        }
        if (cf && g_opt_row < g_nvis && g_vis[g_opt_row] >= 0 && !strcmp(es_opt_defs[g_vis[g_opt_row]].key, "calibrate")) {
            atomic_store(&g_opt_open, 0);
            es_calib_open();
            prev_dir = dir; prev_select = sel; prev_confirm = 1;
            return 0;
        }
        if (cf && g_opt_row < g_nvis && g_vis[g_opt_row] >= 0 && es_opt_defs[g_vis[g_opt_row]].kind == ES_OPT_K_ACT) {   /* "Restore defaults": the same yes/no box */
            g_restart = 2;
            atomic_store(&g_opt_open, 0);
            open_dialog();
            prev_confirm = 1; prev_dir = dir; prev_select = sel;
            return 0;
        }
        if (cf && g_launcher_row && g_opt_row == g_nvis + 1) {     /* "Open the launcher": a clean exit with its own code */
            psp_log("options: open the launcher (exit code %d)\n", ES_EXIT_OPEN_LAUNCHER);
            es_exit_code = ES_EXIT_OPEN_LAUNCHER;
            atomic_store(&g_opt_open, 0);
            psp_window_request_close();
            return 0;
        }
        int close = (sel && !prev_select) || (cancel && !prev_cancel) || esc;
        prev_dir = dir; prev_select = sel; prev_cancel = cancel != 0; prev_confirm = (btns & PAD_CONFIRM) != 0;
        if (close && restart_pending()) {      /* restart-only changes: restart now, or CANCEL puts them back */
            g_restart = 3;
            atomic_store(&g_opt_open, 0);
            open_dialog();
            return 0;
        }
        if (close) {
            psp_log("options: dialog closed at vblank %llu\n", (unsigned long long)psp_display_vblanks());
            atomic_store(&g_opt_open, 0);
            title_reads = 0;
            hold_mask = (int)btns;
        }
        return 0;
    }
    if (!atomic_load(&g_open)) {
        if (hold_mask) {                      /* just closed: hide the keys still held */
            hold_mask &= (int)btns;
            btns &= ~(uint32_t)(PAD_CANCEL | PAD_CONFIRM | PAD_UP | PAD_DOWN | PAD_LEFT | PAD_RIGHT | PAD_SELECT);
            if (hold_mask) btns &= ~(uint32_t)hold_mask;
        }
        const int title = on_title();
        if (title != atomic_load(&g_on_title)) psp_log("title: %s at vblank %llu\n", title ? "shown" : "left", (unsigned long long)psp_display_vblanks());
        es_calib_filter(btns, 0, title);      /* --calibrate: opens on the first title */
        atomic_store(&g_on_title, title);
#ifdef __ANDROID__
        if (atomic_exchange(&g_open_opt_req, 0) && g_enabled) {
            open_options();
            return 0;
        }
#endif
        if (title) title_reads++; else title_reads = 0;
        if (g_enabled && title_reads >= ARM_FRAMES && (btns & PAD_SELECT) && !prev_select) {
            open_options();
            prev_select = 1;
            prev_cancel = cancel != 0;
            prev_dir = (int)(btns & (PAD_UP | PAD_DOWN | PAD_LEFT | PAD_RIGHT));
            return btns & ~(uint32_t)PAD_SELECT;
        }
        prev_select = (btns & PAD_SELECT) != 0;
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
/* the tab bar in the title's place: L, the names (the current one white on an orange bar, the others grey), R */
int djmax_button_effective_style(void);   /* buttons.c */
static void draw_tabs(uint32_t *px, int w, int h, float left, float pw, float cy, float S) {
    const float cw = (pw - 56.0f * S) / (float)(g_ntabs ? g_ntabs : 1);
    for (int i = 0; i < g_ntabs; i++) {
        const float cx = left + 28.0f * S + ((float)i + 0.5f) * cw;
        const int on = i == g_tab;
        if (on) fill_rrect(px, w, h, cx, cy, cw * 0.5f - 2.0f * S, 7.5f * S, 5.0f * S, 0xE08A00, 1.0f);
        const es_exit_text *name = opt_text(es_opt_tab_str[g_tabs[i]]);
        const float fit = (cw - 4.0f * S) * 2.0f / (float)name->w;          /* a long name shrinks into its slot */
        draw_text(px, w, h, name, cx, cy, fit < S ? fit : S, on ? 0xFFFFFF : 0xB0B0B0, 1.0f);
    }
    if (g_ntabs > 1) {
        const int kb = djmax_button_effective_style() == 5;           /* the two Shifts, by their side of the bar */
        const char *lr[2] = { kb ? "Shift" : "L", kb ? "Shift" : "R" };
        const float ts = kb ? S * 0.7f : S;
        for (int k = 0; k < 2; k++) {
            const float cx = k ? left + pw - 15.0f * S : left + 15.0f * S;
            fill_rrect(px, w, h, cx, cy, (kb ? 11.0f : 8.0f) * S, 5.5f * S, 3.0f * S, 0x585858, 1.0f);
            draw_ascii(px, w, h, lr[k], cx - draw_ascii(px, w, h, lr[k], 0, cy, ts, 0xFFFFFF, 1.0f, 0) * 0.5f, cy, ts, 0xFFFFFF, 1.0f, 1);
        }
    }
}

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

static void draw_options(uint32_t *px, int w, int h) {
    float s = (float)w / 480.0f;
    if (s < 1.0f) s = 1.0f;
    const float S = s, pw = 452.0f * S, ph = (g_kb == 1 ? 262.0f : 218.0f) * S, pcx = (float)w * 0.5f, pcy = (float)h * 0.5f;
    const float rr = 6.0f * S, ow = 2.0f * S, top = pcy - ph * 0.5f, left = pcx - pw * 0.5f;
    draw_panel(px, w, h, pcx, pcy, pw, ph, rr, ow);
    if (g_kb) draw_text(px, w, h, opt_text(g_kb == 2 ? ES_OPT_CONTROLLER : ES_OPT_KEYBOARD), pcx, top + 17.0f * S, s, 0xFFFFFF, 1.0f);
    else draw_tabs(px, w, h, left, pw, top + 17.0f * S, S);
    if (g_kb == 1) draw_key_map(px, w, h, left, top + 31.0f * S, S);
    const float row0 = top + (g_kb == 1 ? 80.0f : 36.0f) * S, rh = 16.5f * S, colv = left + 330.0f * S;
    const int nrows = g_kb ? KB_ROWS : opt_rows(), rtop = g_kb ? g_kb_top : g_opt_top, rsel = g_kb ? g_kb_row : g_opt_row;
    for (int r = 0; r < OPT_ROWS && rtop + r < nrows; r++) {
        const int vi = rtop + r;
        const float cy = row0 + ((float)r + 0.5f) * rh;
        const int on = vi == rsel;
        if (on)
            for (int y = (int)(cy - rh * 0.5f + 1); y < (int)(cy + rh * 0.5f - 1); y++)
                for (int x = (int)(left + 10.0f * S); x < (int)(left + pw - 10.0f * S); x++) {
                    if (x < 0 || y < 0 || x >= w || y >= h) continue;
                    float u = ((float)x - (left + 10.0f * S)) / (pw - 20.0f * S);
                    float fade = clampf((u - 0.7f) / 0.3f, 0.0f, 1.0f), m = fade * fade * (3 - 2 * fade);
                    put(px, w, x, y, 255.0f - 145.0f * m, 154.0f - 70.0f * m, 0.0f, 1.0f);
                }
        const unsigned col = on ? 0xFFFFFF : 0xB0B0B0;
        if (g_kb) {                        /* the keyboard list: an action and its key, or "Restore default" */
            if (vi >= LIST_ACTIONS) { draw_text_left(px, w, h, opt_text(g_kb == 2 ? ES_OPT_PAD_RESET : ES_OPT_KB_RESET), left + 18.0f * S, cy, s, col, 1.0f); continue; }
            draw_text_left(px, w, h, opt_text((g_kb == 2 ? es_opt_pad_act : es_opt_kb_act)[ROW_ACTION(vi)]), left + 18.0f * S, cy, s, col, 1.0f);
            char nm[64];
            list_value(ROW_ACTION(vi), nm, sizeof nm);
            const char *shown = (on && g_kb_cap) ? "..." : nm;
            const float kw = !strcmp(shown, "none") ? 0.0f : draw_ascii(px, w, h, shown, 0, cy, s, col, 1.0f, 0);
            if (!strcmp(shown, "none")) draw_text(px, w, h, opt_text(ES_OPT_KB_NONE), colv + 55.0f * S, cy, s, col, 1.0f);
            else draw_ascii(px, w, h, shown, colv + 55.0f * S - kw * 0.5f, cy, s, col, 1.0f, 1);
            continue;
        }
        const int is_launcher = vi >= g_nvis, is_kb = !is_launcher && g_vis[vi] < 0;
        const int o = !is_launcher && g_vis[vi] >= 0 ? g_vis[vi] : 0;
        const es_opt_def *d = &es_opt_defs[o];
        draw_text_left(px, w, h, opt_text(is_launcher ? (vi == g_nvis ? ES_OPT_RESTART : ES_OPT_LAUNCHER) : is_kb ? (g_vis[vi] == -2 ? ES_OPT_CONTROLLER : ES_OPT_KEYBOARD) : d->label), left + 18.0f * S, cy, s, col, 1.0f);
        if (is_kb && on) draw_tri(px, w, h, left + pw - 30.0f * S, cy, 5.0f * S, 1, 0xFFFFFF);
        if (is_kb || is_launcher || d->kind == ES_OPT_K_ACT) continue;
        if (d->kind == ES_OPT_K_PACK && !g_pack) draw_text(px, w, h, opt_text(ES_OPT_NOT_BUILT), colv + 55.0f * S, cy, s, col, 1.0f);
        else if (d->kind == ES_OPT_K_NUM) {
            char num[20];
            snprintf(num, sizeof num, g_val[o] ? "%+d ms" : "%d ms", g_val[o]);
            const float nw = draw_ascii(px, w, h, num, 0, cy, s, col, 1.0f, 0);
            draw_ascii(px, w, h, num, colv + 55.0f * S - nw * 0.5f, cy, s, col, 1.0f, 1);
        } else if (g_val[o] >= 0) draw_text(px, w, h, opt_text(d->str[g_val[o]]), colv + 55.0f * S, cy, s, col, 1.0f);
        if (on) {
            draw_tri(px, w, h, colv - 4.0f * S, cy, 5.0f * S, -1, 0xFFFFFF);
            draw_tri(px, w, h, colv + 114.0f * S, cy, 5.0f * S, 1, 0xFFFFFF);
        }
    }
    if (nrows > OPT_ROWS) {            /* a scroll hint: small marks at the right edge */
        if (rtop > 0) draw_tri(px, w, h, left + pw - 14.0f * S, row0 - 5.0f * S, 4.0f * S, 1, 0x909090);
        if (rtop + OPT_ROWS < nrows) draw_tri(px, w, h, left + pw - 14.0f * S, row0 + (float)OPT_ROWS * rh + 5.0f * S, 4.0f * S, -1, 0x909090);
    }
    if (g_kb) {
        if (g_kb_msg > 0) draw_text(px, w, h, opt_text(ES_OPT_KB_RESERVED), pcx, top + ph - 17.0f * S, s, 0xFFC040, 1.0f);
        else if (g_kb_cap) draw_text(px, w, h, opt_text(g_kb == 2 ? ES_OPT_PAD_PRESS : ES_OPT_KB_PRESS), pcx, top + ph - 17.0f * S, s, 0xFFC040, 1.0f);
    } else if (g_launcher_row && g_opt_row == g_nvis)
        draw_text(px, w, h, opt_text(ES_OPT_RESTART_HINT), pcx, top + ph - 17.0f * S, s, 0xFFC040, 1.0f);
    else if (g_opt_row < g_nvis && g_vis[g_opt_row] >= 0) {
        const es_opt_def *d = &es_opt_defs[g_vis[g_opt_row]];
        const int hint = d->kind == ES_OPT_K_PACK && g_pack_msg > 0 ? ES_OPT_TEXPACK_HINT       /* tried to turn on a pack that is not built */
                       : !strcmp(d->key, "texpack_model") ? ES_OPT_MODEL_HINT                  /* the pack is rebuilt in the launcher */
                       : d->live == 0 ? ES_OPT_NOTE : -1;
        if (hint >= 0) draw_text(px, w, h, opt_text(hint), pcx, top + ph - 17.0f * S, s, 0xFFC040, 1.0f);
    }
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
        memset(g_back.px, 0, (size_t)g_bg_w * (size_t)g_bg_h * 4u);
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

/* The worker's picture is the dialog over black, so premultiplied; the panel is opaque but for its antialiased edge. */
static void opt_overlay(uint32_t *px, int w, int h) {
    const float s = (float)w / 480.0f < 1.0f ? 1.0f : (float)w / 480.0f;
    const float pw = 452.0f * s, ph = (g_kb == 1 ? 262.0f : 218.0f) * s, pcx = (float)w * 0.5f, pcy = (float)h * 0.5f, rr = 6.0f * s;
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
        memset(g_front.px, 0, (size_t)w * (size_t)h * 4u);
        draw_options(g_front.px, w, h);
        g_front.hash = g_opt_hash; g_front_ok = 1;
        atomic_store(&g_bg_state, 0);                  /* a finished back buffer is older than this */
    }
    const int x0 = (int)(pcx - pw * 0.5f) - 2, x1 = (int)(pcx + pw * 0.5f) + 2;
    const int y0 = (int)(pcy - ph * 0.5f) - 2, y1 = (int)(pcy + ph * 0.5f) + 2;
    const int ix0 = (int)(pcx - pw * 0.5f + rr) + 2, ix1 = (int)(pcx + pw * 0.5f - rr) - 2;
    for (int y = y0 < 0 ? 0 : y0; y < y1 && y < h; y++) {
        const int solid = fabsf((float)y + 0.5f - pcy) < ph * 0.5f - rr - 2.0f;
        for (int x = x0 < 0 ? 0 : x0; x < x1 && x < w; x++) {
            if (solid && x == ix0 && ix1 > ix0 && ix1 <= w) {
                memcpy(px + (size_t)y * w + x, g_front.px + (size_t)y * w + x, (size_t)(ix1 - ix0) * 4u);
                x = ix1 - 1;
                continue;
            }
            const float cover = clampf(0.5f - sd_rrect((float)x + 0.5f - pcx, (float)y + 0.5f - pcy, pw * 0.5f, ph * 0.5f, rr), 0.0f, 1.0f);
            if (cover <= 0.0f) continue;
            const uint32_t c = g_front.px[(size_t)y * w + x], d = px[(size_t)y * w + x];
            uint32_t out = 0xFF000000u;
            for (int sh = 0; sh < 24; sh += 8) {
                const uint32_t v = ((c >> sh) & 255u) + (uint32_t)((float)((d >> sh) & 255u) * (1.0f - cover) + 0.5f);
                out |= (v > 255u ? 255u : v) << sh;
            }
            px[(size_t)y * w + x] = out;
        }
    }
}

/* "0.4" for 0.4.0, "0.3.1" for 0.3.1: the CMake project() version without a trailing ".0" (the glyphs are the speed label's) */
const char *es_version_short(void) {
    static char v[16];
    snprintf(v, sizeof v, "%s", EMOTIONALSENSE_VERSION);
    size_t n = strlen(v);
    if (n > 2 && !strcmp(v + n - 2, ".0")) v[n - 2] = 0;
    return v;
}


/* The title's hint "Press [SELECT] for options": the symbol follows the button style in use (buttons.c): the SELECT pill for
 * PlayStation, the View button (two squares) for Xbox and Steam Deck, the minus for Switch. Own shapes, nothing of the game's art. */
extern int djmax_button_effective_style(void);   /* buttons.c: 1 playstation, 2 xbox, 3 steamdeck, 4 switch */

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
int es_exit_is_open(void) { return atomic_load(&g_open) || atomic_load(&g_opt_open); }

/* A number that changes whenever what es_exit_overlay draws changes (psp_window_set_overlay_gen): a hash of every
 * variable the drawing reads, so no change of state can be forgotten. Never 0. */
static uint64_t gen_mix(uint64_t h, uint64_t v) { return (h ^ v) * 1099511628211ull; }
uint64_t es_exit_overlay_gen(void) {
    uint64_t h = 14695981039346656037ull;
    const int opt = atomic_load(&g_opt_open), open = atomic_load(&g_open), title = atomic_load(&g_on_title);
    h = gen_mix(h, (uint64_t)opt | (uint64_t)open << 1 | (uint64_t)title << 2 | (uint64_t)g_lang << 4);
    if (es_calib_active()) {             /* draw_calib reads nothing but the view */
        es_calib_view v;
        memset(&v, 0, sizeof v);
        es_calib_get_view(&v);
        for (size_t i = 0; i < sizeof v; i++) h = gen_mix(h, ((const unsigned char *)&v)[i]);
    }
    if (opt) {
        h = gen_mix(h, (uint64_t)g_kb | (uint64_t)(g_kb_cap > 0) << 7 | (uint64_t)(g_kb_msg > 0) << 2 | (uint64_t)g_restart << 3 | (uint64_t)g_pack << 5 | (uint64_t)(g_pack_msg > 0) << 6);
        h = gen_mix(h, (uint64_t)(unsigned)g_opt_row | (uint64_t)(unsigned)g_opt_top << 16 | (uint64_t)(unsigned)g_tab << 32 | (uint64_t)(unsigned)g_kb_row << 40 | (uint64_t)(unsigned)g_kb_top << 52);
        h = gen_mix(h, (uint64_t)g_nvis | (uint64_t)g_ntabs << 8 | (uint64_t)g_launcher_row << 16);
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
    if (g_restart) draw_text(px, w, h, opt_text(g_restart == 3 ? ES_OPT_APPLY_Q : g_restart == 2 ? ES_OPT_RESTORE_Q : ES_OPT_RESTART_Q), pcx, pcy - ph * 0.5f + 56.6f * S, s, 0xFFFFFF, 1.0f);
    else draw_text(px, w, h, &tx[0], pcx, pcy - ph * 0.5f + 56.6f * S, s, 0xFFFFFF, 1.0f);
    /* YES and NO: bars 90 x 25 units, 49 units either side of the centre */
    for (int k = 0; k < 2; k++) {
        const float cx = pcx + (k == 0 ? -49.0f : 49.0f) * S, cy = pcy - ph * 0.5f + 111.5f * S;
        const es_exit_text *bt = g_restart == 3 ? opt_text(k == 0 ? ES_OPT_BTN_RESTART : ES_OPT_BTN_CANCEL) : &tx[1 + k];
        if (sel == k) {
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
