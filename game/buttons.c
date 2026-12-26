/* buttons.c -- the button style (round 36, B) and the 2T triggers (T).
 *
 *  B  The game draws PlayStation symbols. The host repaints the uploaded copy of the textures
 *     that hold them (rules in hle_djmax.c) as the style says: xbox / steamdeck / switch letters,
 *     composed with the confirm-with-cross swap (button_style.h). `auto` follows the controller
 *     that last pressed something (psp_window_pad_kind), keeps the current style when only the
 *     keyboard is used, and starts as PlayStation.
 *  T  triggers_2t = stick: during a 3.2T/4.2T/6.2T song the triggers are the PSP stick's X axis
 *     (psprecomp does the mapping, this file answers "now?"). */

#include "edition.h"
#include <psprecomp/hle.h>
#include <psprecomp/mem.h>
#include <psprecomp/render.h>
#include <psprecomp/window.h>
#include "psprecomp/log.h"

#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#include "button_style.h"

int djmax_swap_now(void);                /* hle_djmax.c */
int djmax_playing(void);                 /* guest_patches.c */
int djmax_song_paused(void);
int es_calib_active(void);                /* calib.c */
int es_calib_tapping(void);
int djmax_confirm_cross(void);
void djmax_install_glyph_rules(void);

int djmax_button_style = BS_AUTO;        /* the option */
int djmax_triggers_stick = 1;            /* the option: 1 stick (default), 0 lr */

/* ---- T ---- */
#define STYLE_BYTE ES_STYLE_BYTE           /* options struct 0x130E58 +5: 0 4T, 1 6T, 2 3.2T, 3 4.2T, 4 6.2T */

static int triggers_as_stick_now(void) {
    /* The gameplay scene and the style byte only: the answer must not depend on the song player's
     * flag (PAUSE / start / a player that changed), which is what the first version read. Outside
     * a song nothing reads the stick as a side note, so a trigger as the stick there is harmless. */
    if (!djmax_triggers_stick || psp_scene_now() != 3u) return 0;
    uint8_t st = psp_read8(STYLE_BYTE);
    return st >= 2 && st <= 4;
}

/* ---- B ---- */
static int g_auto_style = BS_PLAYSTATION;    /* what `auto` resolved to last */
static int g_cur_id = -1;

/* What the prompt of symbol `sym` shows: the confirm swap, then the player's controller map (a face action on a button that
 * is not a face one keeps its own symbol: the prompts can only draw the four). */
static bs_look look_for(int style, int swap, int sym) {
    if (style == BS_KEYBOARD) {          /* the menu keys are fixed: the prompt's action names them, no swap and no controller map */
        const int confirm_sym = ES_NATIVE_CONFIRM_CROSS ? 0 : 1;
        bs_look r = { 0, "xost"[sym & 3], 0, "" };
        snprintf(r.key, sizeof r.key, "%s", sym == 2 ? "CTL" : sym == 3 ? "TAB" : sym == confirm_sym ? "ENT" : "ESC");
        return r;
    }
    if (swap && sym < 2) sym = 1 - sym;
    const int f = psp_window_pad_face(sym);
    return bs_resolve(style, 0, f < 0 ? sym : f);
}

int djmax_button_effective_style(void) {
    if (djmax_button_style != BS_AUTO) return djmax_button_style;
    switch (psp_window_pad_kind()) {
    case 1: g_auto_style = BS_XBOX; break;
    case 2: g_auto_style = BS_PLAYSTATION; break;
    case 3: g_auto_style = BS_SWITCH; break;
    case 4: g_auto_style = BS_STEAMDECK; break;
    case PSP_PAD_KIND_KEYBOARD: g_auto_style = BS_KEYBOARD; break;
    default: break;                          /* nothing pressed yet: keep the current one */
    }
    return g_auto_style;
}

/* For the host's own overlays (the exit dialog): the letter of the button that runs the confirm
 * (what_confirm = 1) or the cancel action, 0 + *shows for a PlayStation symbol. */
bs_look djmax_button_for_action(int confirm) {
    const int cross = djmax_confirm_cross();
    /* the physical position that confirms: circle position unless confirm-with-cross */
    const int phys_sym = confirm ? (cross ? 0 : 1) : (cross ? 1 : 0);
    return look_for(djmax_button_effective_style(), 0, phys_sym);
}

/* Every vblank: the style or the swap changed -> a new glyph map. */
void djmax_buttons_tick(void) {
    const int style = djmax_button_effective_style();
    const int swap = djmax_swap_now();
    /* in a menu the keyboard's keys are fixed (psp_window_set_menu_keys); in a song the player's map applies */
    /* Enter is START too, except in the pause, where they differ (START resumes). In a calibration Space taps, so Enter is
     * free to be its START (finish). */
    const int calib = es_calib_active();
    const int extra = calib ? 0x0008 | PSP_MENU_CALIBRATING : djmax_song_paused() ? 0 : 0x0008;
    psp_window_set_menu_keys(djmax_playing() && !es_calib_tapping() ? 0 : (djmax_confirm_cross() ? 0x4000 : 0x2000) | extra);
    /* never 0: even PlayStation rewrites the shoulder pills ("L1" / "R1") */
    int id = style * 2 + swap + 1;
    for (int i = 0; i < 4; i++) id += (psp_window_pad_face(i) + 1) << (8 + 3 * i);
    if (id == g_cur_id) return;
    psp_glyph_map m;
    memset(&m, 0, sizeof m);
    m.id = (uint32_t)id;
    for (int sym = 0; sym < 4; sym++) {
        bs_look l = look_for(style, swap, sym);
        m.look[sym].letter = l.letter;
        m.look[sym].shows = l.shows;
        m.look[sym].rgb = l.rgb;
        memcpy(m.look[sym].label, l.key, sizeof l.key);
    }
    for (int w = 0; w < 4; w++) {                  /* the pills: START, SELECT, L, R (look 4..7) */
        bs_pill p = bs_pill_look(style, w);
        memcpy(m.look[4 + w].label, p.label, sizeof p.label);
        m.look[4 + w].rgb = p.rgb;
    }
    psp_render_set_glyph_map(&m);
    psp_log("buttons: style %d, confirm swap %d (map %d)\n", style, swap, id);
    g_cur_id = id;
}

void djmax_buttons_init(void) {
    /* RecompLauncher tells which pad family the user has before any controller is seen
     * (RECOMPLAUNCHER_PAD = xbox | playstation). `auto` starts from it; a controller that
     * connects later still decides. Only when the option is auto: a named style always wins. */
    const char *hint = getenv("RECOMPLAUNCHER_PAD");
    if (djmax_button_style == BS_AUTO && hint) {
        if (!strcmp(hint, "xbox")) g_auto_style = BS_XBOX;
        else if (!strcmp(hint, "playstation")) g_auto_style = BS_PLAYSTATION;
        psp_log("buttons: RECOMPLAUNCHER_PAD=%s -> auto starts as style %d\n", hint, g_auto_style);
    }
    djmax_install_glyph_rules();
    psp_ctrl_set_trigger_hook(triggers_as_stick_now);
}
