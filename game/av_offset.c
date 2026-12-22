/* av_offset.c -- the score player (the judge object) integrates clock deltas into "ms still to turn into ticks" (+16, double):
 * a negative value holds the score back (notes and judgment later), a positive one jumps ahead. The BGM starts on its own and
 * does not move. The video offset shifts the elapsed fractional tick (+40) and the current tick (+48) only while the notes are drawn. */
#include "edition.h"
#include "av_offset.h"

#include <psprecomp/cpu.h>
#include <psprecomp/log.h>
#include <psprecomp/mem.h>

#include <math.h>
#include <stdlib.h>
#include <string.h>

static int g_audio_ms, g_video_ms;

static int parse(const char *name, const char *s, int lo, int hi)
{
    if (!s || !*s) return 0;
    char *end;
    long v = strtol(s, &end, 10);
    if (*end || v < lo || v > hi) {
        psp_log("emotionalsense: invalid %s '%s' (%d..%d ms), using 0\n", name, s, lo, hi);
        return 0;
    }
#ifndef ES_FN_SCORE_DRAW
    if (v) { psp_log("emotionalsense: %s has no effect in this edition\n", name); return 0; }
#endif
    return (int)v;
}

void es_av_offset_set(const char *audio, const char *video)
{
    g_audio_ms = parse("audio offset", audio, ES_AUDIO_OFFSET_MIN, ES_AUDIO_OFFSET_MAX);
    g_video_ms = parse("video offset", video, ES_VIDEO_OFFSET_MIN, ES_VIDEO_OFFSET_MAX);
    if (g_audio_ms || g_video_ms) psp_log("av_offset: audio %d ms, video %d ms\n", g_audio_ms, g_video_ms);
}

void es_av_offset_get(int *audio_ms, int *video_ms) { *audio_ms = g_audio_ms; *video_ms = g_video_ms; }
void es_av_offset_apply(int audio_ms, int video_ms) { g_audio_ms = audio_ms; g_video_ms = video_ms; }

#ifdef ES_FN_SCORE_DRAW
static uint64_t read64(uint32_t a) { return psp_read32(a) | (uint64_t)psp_read32(a + 4) << 32; }
static void write64(uint32_t a, uint64_t v) { psp_write32(a, (uint32_t)v); psp_write32(a + 4, (uint32_t)(v >> 32)); }
static double as_double(uint64_t v) { double d; memcpy(&d, &v, sizeof d); return d; }

es_av_start es_av_start_before(int in_play)
{
    es_av_start s = { psp_cpu.r[PSP_REG_A0], 0, psp_cpu.r[PSP_REG_RA] == ES_RA_SOUND_RESUME, in_play };
    /* a resume restarts at the current tick, which can still be 0 during the delay: the return address tells them apart */
    if (s.play && s.resume) s.accum = read64(s.obj + ES_SCORE_OFF_ACCUM);
    return s;
}

void es_av_start_after(es_av_start s)
{
    if (!s.play) return;
    if (s.resume) {
        if (as_double(s.accum) < 0.0) write64(s.obj + ES_SCORE_OFF_ACCUM, s.accum);
    } else if (g_audio_ms) {
        double d = -(double)g_audio_ms;
        uint64_t bits;
        memcpy(&bits, &d, sizeof bits);
        write64(s.obj + ES_SCORE_OFF_ACCUM, bits);
        psp_log("av_offset: score %s %d ms at song start\n", g_audio_ms > 0 ? "delayed" : "advanced", abs(g_audio_ms));
    }
}

void ES_REAL(ES_FN_SCORE_DRAW)(void);
void ES_WRAP(ES_FN_SCORE_DRAW)(void)
{
    const uint32_t obj = psp_cpu.r[PSP_REG_A0];
    const double dur = g_video_ms ? as_double(read64(obj + ES_SCORE_OFF_TICK_MS)) : 0.0;
    if (!(dur > 0.001 && dur < 1000.0)) { ES_REAL(ES_FN_SCORE_DRAW)(); return; }
    /* the elapsed (fractional) ticks place the notes on the lane, the tick decides which of them are in sight */
    const uint32_t tick = psp_read32(obj + ES_SCORE_OFF_TICK);
    const uint64_t elapsed = read64(obj + ES_SCORE_OFF_ELAPSED);
    const long shifted = (long)tick + lround(g_video_ms / dur);
    const double moved = as_double(elapsed) + g_video_ms / dur;
    uint64_t bits;
    memcpy(&bits, &moved, sizeof bits);
    psp_write32(obj + ES_SCORE_OFF_TICK, shifted < 0 ? 0u : (uint32_t)shifted);
    write64(obj + ES_SCORE_OFF_ELAPSED, bits);
    /* the bar lines are placed from the lane's own copy of the elapsed ticks */
    const uint32_t lane = psp_read32(obj + ES_O_JUDGE_LANE);
    const int has_lane = psp_mem_ptr(lane + ES_LANE_OFF_ELAPSED, 8) != NULL;
    const uint64_t lane_elapsed = has_lane ? read64(lane + ES_LANE_OFF_ELAPSED) : 0;
    if (has_lane) {
        const double l = as_double(lane_elapsed) + g_video_ms / dur;
        memcpy(&bits, &l, sizeof bits);
        write64(lane + ES_LANE_OFF_ELAPSED, bits);
    }
    ES_REAL(ES_FN_SCORE_DRAW)();
    if (has_lane) write64(lane + ES_LANE_OFF_ELAPSED, lane_elapsed);
    psp_write32(obj + ES_SCORE_OFF_TICK, tick);
    write64(obj + ES_SCORE_OFF_ELAPSED, elapsed);
}
#else
es_av_start es_av_start_before(int in_play) { (void)in_play; return (es_av_start){ 0 }; }
void es_av_start_after(es_av_start s) { (void)s; }
#endif
