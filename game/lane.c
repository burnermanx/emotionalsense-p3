/* lane.c -- exact notes for high fps: each quad of the lane (notes, long notes, bar lines) is marked, as the game writes it, with the place it has at an
 * exact time (psprecomp/hfps.h), so the presenter does not guess which draws are notes. The game places them from its tick with the fraction,
 *   y = line - (tick - elapsed) * speed * 48 / ticks per beat,
 * so what it writes is already exact for the millisecond the song's clock last read: only that time, the speed and the limits are added here.
 * Judging and score are not touched, nor the draws, but for notes and bar lines about to come in at the top, which are drawn a little earlier (LEAD).
 *
 * EMOTIONALSENSE_LANE_LOG=<file> writes what is behind each quad (scripts/measure_lane.py): "K vb clock_us clock_ms elapsed tick_ms" once per frame with
 * notes, then "N vb vaddr kind part start end cap speed tpb line clip x0 y0 x1 y1" (kind T note, H long note, S its side track piece, B bar line). */
#include "edition.h"
#include "lane.h"

#include <psprecomp/cpu.h>
#include <psprecomp/dispatch.h>
#include <psprecomp/hfps.h>
#include <psprecomp/hle.h>
#include <psprecomp/mem.h>

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#ifdef ES_FN_LANE_RECT
#define QUAD_BYTES   0x60u           /* 4 vertices of 24 bytes */
#define JUDGE_MS     8u              /* u32: the clock's ms at the last update */
#define LANE_LINE_H  4796u           /* float: a long note goes this + 5 below the line */
#define LANE_TPB     0x1930u
#define SPRITE_CAP   2304u           /* float: height of a long note's ends */

static int g_on;
static FILE *g_f;
static uint32_t g_judge, g_lane, g_rect;     /* 0 = the lane is not being drawn */
static char g_kind;                          /* the rectangle being drawn, 0 = not the lane's */
static int g_part, g_ok;
static double g_start, g_end, g_tick_ms;     /* ticks from now to the note and to its end */
static float g_cap;
static float g_lead;                         /* how far down a note still above the screen was moved, to be drawn all the same */
static uint64_t g_us;

static float rf(uint32_t a)
{
    const uint32_t b = psp_read32(a);
    float f;
    memcpy(&f, &b, sizeof f);
    return f;
}

static double rd(uint32_t a)
{
    const uint64_t b = psp_read32(a) | (uint64_t)psp_read32(a + 4) << 32;
    double d;
    memcpy(&d, &b, sizeof d);
    return d;
}

static FILE *probe(void)
{
    static int init;
    if (!init) {
        init = 1;
        const char *p = getenv("EMOTIONALSENSE_LANE_LOG");
        if (p && *p) g_f = fopen(p, "w");
    }
    return g_f;
}

/* The game draws a note or a bar line once it is on the screen, and the presenter shows it up to 3 vblanks further down: it would come up below the top.
 * One that arrives within LEAD vblanks is drawn above the screen. The bar line loop ends at the first line above f26, which it keeps at 0. */
#define LEAD 4.0
static int guest_call(psp_fn_t fn, uint32_t ra)
{
    (void)fn;
    if (ra == ES_RA_LANE_BARS && g_judge && g_on && g_ok) {
        const uint32_t lane = psp_cpu.r[PSP_REG_S0];
        psp_cpu.f[26] = (float)(-LEAD * (1001.0 / 60.0) / g_tick_ms * (double)rf(lane + ES_O_LANE_SPEED) * 48.0 / (double)psp_read32(lane + LANE_TPB));
    }
    return 0;
}

void es_lane_exact(int on)
{
    g_on = hfps_exact = on;
    if (on) psp_set_guest_call_hook(guest_call);      /* never taken off: another thread may be about to call it */
}

void es_lane_begin(uint32_t judge)
{
    static uint32_t of, was;
    if (!probe() && !g_on) return;
    const uint32_t ms = psp_read32(judge + JUDGE_MS);
    g_ok = !(judge == of && ms == was);      /* the song's clock stands still: a pause, the end */
    of = judge; was = ms;
    g_tick_ms = rd(judge + ES_SCORE_OFF_TICK_MS);
    if (!(g_tick_ms > 0.001 && g_tick_ms < 1000.0)) g_ok = 0;
    g_us = (uint64_t)ms * 1000u;             /* the clock is the system time the presenter uses, cut to ms */
    g_judge = judge;
    if (g_f) fprintf(g_f, "K %llu %llu %u %.6f %.6f\n", (unsigned long long)psp_display_vblanks(), (unsigned long long)psp_clock_us(), ms, rd(judge + ES_SCORE_OFF_ELAPSED), g_tick_ms);
}

void es_lane_end(void) { g_judge = 0; }

static void quad(uint32_t vtx)
{
    const float x0 = rf(g_rect), y0 = rf(g_rect + 4), x1 = rf(g_rect + 8), y1 = rf(g_rect + 12), none = 1e6f;
    const float speed = rf(g_lane + ES_O_LANE_SPEED), line = rf(g_lane + ES_O_LANE_LINE), clip = line + rf(g_lane + LANE_LINE_H) + 5.f;
    const double px = (double)speed * 48.0 / (double)psp_read32(g_lane + LANE_TPB);
    if (g_ok && g_on) {
        hfps_mark m = { vtx, x0, y0, x1, y1, { { y0, y1 }, { none, none }, -none, (float)(px * (1001.0 / 60.0) / g_tick_ms), g_us } };
        /* before its time a note does not go past the place of a perfect hit: one that is hit is gone in the game's next frame */
        const int before = g_kind == 'T' || g_kind == 'B' ? y1 <= line : g_start >= 0;
        if (g_kind != 'H') {
            if (before) { m.at.hi[0] = line - (y1 - y0); m.at.hi[1] = line; }
        } else {                             /* the ends are cut at the top of the screen and at `clip`: from the place they have without that */
            const float b = (float)((double)line - g_start * px), t = (float)((double)line - g_end * px);
            const float head = before ? line : clip, neck = before ? line - g_cap : clip;
            m.at.lo = 0.f;
            if (g_part == 0) { m.at.y[0] = t; m.at.y[1] = t + g_cap; }
            else if (g_part == 1) { m.at.y[0] = t + g_cap; m.at.y[1] = b - g_cap; m.at.hi[0] = clip; m.at.hi[1] = neck; }
            else { m.at.y[0] = b - g_cap; m.at.y[1] = b; m.at.hi[0] = neck; m.at.hi[1] = head; }
        }
        hfps_mark_put(&m);
    }
    if (g_f) fprintf(g_f, "N %llu %08x %c %d %.6f %.6f %.3f %.5f %u %.3f %.3f %.4f %.4f %.4f %.4f\n", (unsigned long long)psp_display_vblanks(), vtx & 0x0FFFFFFFu, g_kind, g_part,
                     g_start, g_end, (double)g_cap, (double)speed, psp_read32(g_lane + LANE_TPB), (double)line, (double)clip, (double)x0, (double)y0, (double)x1, (double)y1);
}

void ES_REAL(ES_FN_GU_GETMEM)(void);
void ES_WRAP(ES_FN_GU_GETMEM)(void)
{
    const uint32_t size = psp_cpu.r[PSP_REG_A0];
    ES_REAL(ES_FN_GU_GETMEM)();
    if (!g_kind || size != QUAD_BYTES) return;
    quad(psp_cpu.r[PSP_REG_V0]);             /* here, before the list has the draw: the GE runs on its own thread */
    g_kind = 0;
}

static void wf(uint32_t a, float f)
{
    uint32_t b;
    memcpy(&b, &f, sizeof b);
    psp_write32(a, b);
}

/* A note due within LEAD is moved down past the game's test here, and its rectangle back up in ES_FN_LANE_RECT. */
void ES_REAL(ES_FN_LANE_NOTE)(void);
void ES_WRAP(ES_FN_LANE_NOTE)(void)
{
    if (g_judge && g_on && g_ok) {
        const uint32_t lane = psp_cpu.r[PSP_REG_A0];
        const double px = (double)rf(lane + ES_O_LANE_SPEED) * 48.0 / (double)psp_read32(lane + LANE_TPB), ticks = LEAD * (1001.0 / 60.0) / g_tick_ms;
        uint64_t b = psp_cpu.r[PSP_REG_A2] | (uint64_t)psp_cpu.r[PSP_REG_A3] << 32;
        double away;
        memcpy(&away, &b, sizeof away);
        const double y = (double)rf(lane + ES_O_LANE_LINE) - away * px;
        if (y < 0 && y >= -ticks * px) {
            g_lead = (float)(ticks * px);
            away -= ticks;
            memcpy(&b, &away, sizeof b);
            psp_cpu.r[PSP_REG_A2] = (uint32_t)b;
            psp_cpu.r[PSP_REG_A3] = (uint32_t)(b >> 32);
        }
    }
    ES_REAL(ES_FN_LANE_NOTE)();
    g_lead = 0.f;
}

void ES_REAL(ES_FN_LANE_RECT)(void);
void ES_WRAP(ES_FN_LANE_RECT)(void)
{
    if (g_judge) {
        const uint32_t ra = psp_cpu.r[PSP_REG_RA], sp = psp_cpu.r[PSP_REG_SP];
        g_part = 0; g_start = g_end = 0; g_cap = 0.f;
        if (ra == ES_RA_LANE_SPRITE && psp_read32(sp + 20) == ES_RA_LANE_NOTE) g_kind = 'T';
        else if (ra == ES_RA_LANE_BAR) g_kind = 'B';
        else if (ra == ES_RA_LANE_HOLD || ra == ES_RA_LANE_HOLD + 0xACu || ra == ES_RA_LANE_HOLD + 0x160u || ra == ES_RA_LANE_HOLD + 0x1F4u) {
            g_part = ra == ES_RA_LANE_HOLD ? 0 : ra == ES_RA_LANE_HOLD + 0xACu ? 1 : ra == ES_RA_LANE_HOLD + 0x160u ? 2 : 3;
            g_kind = g_part == 3 ? 'S' : 'H';
            g_start = rd(sp); g_end = rd(sp + 8);
            g_cap = rf(psp_cpu.r[20] + SPRITE_CAP);
        }
        g_lane = psp_read32(g_judge + ES_O_JUDGE_LANE);
        g_rect = psp_cpu.r[PSP_REG_A1];
    }
    const uint32_t rect = psp_cpu.r[PSP_REG_A1];
    const float lead = g_kind == 'T' ? g_lead : 0.f, y0 = lead ? rf(rect + 4) : 0.f, y1 = lead ? rf(rect + 12) : 0.f;
    if (lead) { wf(rect + 4, y0 - lead); wf(rect + 12, y1 - lead); }
    ES_REAL(ES_FN_LANE_RECT)();
    if (lead) { wf(rect + 4, y0); wf(rect + 12, y1); }
    g_kind = 0;
}
#else
void es_lane_exact(int on) { (void)on; }
void es_lane_begin(uint32_t judge) { (void)judge; }
void es_lane_end(void) {}
#endif
