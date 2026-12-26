/* hfps.c -- what the renderer needs to know to draw the lane between two guest vblanks (high fps).
 *
 * At each publish the renderer asks (psp_render_set_hfps_motion): does the lane scroll now, how fast and where
 * is the judgment line. The notes fall at BPM / 60 x K x speed pixels a second (docs/speed.md, K = 48.0 for the
 * 480x272 picture, measured on two songs), so per guest vblank at 59.94 Hz:
 *
 *   vy = judge+0x20 (the song's current tempo) / 60 x K x lane+0x1944 (the current speed) / 59.94
 *
 * Both are read at the publish, so a tempo change or the easing of the speed shows from that very frame. Not while
 * the song is paused or not running, nor outside the gameplay scene. */

#include "edition.h"
#include <psprecomp/hle.h>
#include <psprecomp/log.h>
#include <psprecomp/mem.h>
#include <psprecomp/render.h>

#include <stdint.h>
#include <stdlib.h>
#include <string.h>

int djmax_song_paused(void);     /* guest_patches.c */

#define APP_PTR     ES_APP_PTR
#define SCENE_PLAY  3
#define LANE_K      48.0f        /* pixels (480x272) per beat at speed 1 */
#define VBLANK_HZ   59.94f

static int ram_ptr(uint32_t a) { return a >= 0x08000000u && a < 0x0A000000u; }

static float load_f(uint32_t a)
{
    uint32_t b = psp_read32(a);
    float f;
    memcpy(&f, &b, 4);
    return f;
}

static int motion(psp_hfps_motion *out)
{
    if (psp_scene_now() != SCENE_PLAY || djmax_song_paused()) return 0;
    uint32_t app = psp_read32(APP_PTR);
    if (!ram_ptr(app)) return 0;
    uint32_t scene = psp_read32(app + 0);
    if (!ram_ptr(scene)) return 0;
    uint32_t judge = psp_read32(scene + ES_O_SCENE_JUDGE);
    if (!ram_ptr(judge) || !psp_mem_ptr(judge + ES_O_JUDGE_LANE_END, 4)) return 0;
    uint32_t lane = psp_read32(judge + ES_O_JUDGE_LANE);
    if (!ram_ptr(lane) || !psp_mem_ptr(lane + ES_O_LANE_END, 4) || !psp_mem_ptr(lane + ES_O_LANE_LINE_END, 4)) return 0;
    const float bpm = load_f(judge + ES_O_JUDGE_BPM), speed = load_f(lane + ES_O_LANE_SPEED), line = load_f(lane + ES_O_LANE_LINE);
    if (!(bpm >= 30.f && bpm <= 1000.f) || !(speed > 0.f && speed < 100.f)) return 0;
    {   /* a diagnosis aid: what the formula reads, when it changes (EMOTIONALSENSE_HFPS_LOG) */
        static float lb, ls; static int on = -1;
        if (on < 0) { const char *e = getenv("EMOTIONALSENSE_HFPS_LOG"); on = e && *e; }
        if (on && (bpm != lb || speed != ls)) { lb = bpm; ls = speed; psp_log("hfps: bpm %.3f speed %.4f\n", (double)bpm, (double)speed); }
    }
    out->vy = bpm / 60.f * LANE_K * speed / VBLANK_HZ;
    out->line_y = line > 100.f && line < 272.f ? line : 199.f;
    return 1;
}

/* host.c: --high-fps on. */
void djmax_hfps_init(void)
{
    psp_render_high_fps_60 = 1;    /* a 60 Hz screen too: each refresh shows the notes where they will be then */
    psp_render_set_hfps_motion(motion);
}
