/* av_offset.c -- audio offset: the notes of the player's tracks are moved in the parsed chart, so the draw, the judgment and
 * the long notes move together while the score's own sounds stay with the background music (which starts by itself). The video
 * offset, and the audio one for the bar lines, shift what the draw of the notes reads, only while it draws. */
#include "edition.h"
#include "av_offset.h"
#include "keysounds.h"
#include "lane.h"

#include <psprecomp/cpu.h>
#include <psprecomp/log.h>
#include <psprecomp/mem.h>

#include <math.h>
#include <stdlib.h>
#include <string.h>

static int g_audio_ms, g_video_ms, g_music;
static uint8_t g_bank[64];          /* track -> whose sounds it plays, for the chart just parsed; 0 = its own */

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

void es_keysounds_set(const char *s)
{
    g_music = s && !strcmp(s, "music");
    if (s && *s && !g_music && strcmp(s, "buttons")) psp_log("emotionalsense: unknown keysounds '%s', using buttons\n", s);
    if (g_music) psp_log("av_offset: keysounds play with the music\n");
}

void es_av_offset_get(int *audio_ms, int *video_ms) { *audio_ms = g_audio_ms; *video_ms = g_video_ms; }
void es_av_offset_apply(int audio_ms, int video_ms) { g_audio_ms = audio_ms; g_video_ms = video_ms; }

#ifdef ES_FN_SCORE_DRAW
static uint64_t read64(uint32_t a) { return psp_read32(a) | (uint64_t)psp_read32(a + 4) << 32; }
static void write64(uint32_t a, uint64_t v) { psp_write32(a, (uint32_t)v); psp_write32(a + 4, (uint32_t)(v >> 32)); }
static double as_double(uint64_t v) { double d; memcpy(&d, &v, sizeof d); return d; }

/* chart: +8 ticks of 4 beats, +0x1C 64 track pointers; track: {u32 id, 512 x 20-byte events, u32 0, u32 count};
 * event: {tick, type | track << 8, data, duration, 0}; type 1 a note, type 5 a tempo (float data). */
#define CHART_TRACKS 0x1Cu
#define TRACK_COUNT  0x2804u
#define MOVED        0x56414F45u        /* in an event's last word: the list is built again from the same chart (seek, resume) */

typedef struct { double tick, ms, tick_ms; } tempo;

static double ms_of(const tempo *m, int n, double tick)
{
    int i = n - 1;
    while (i > 0 && m[i].tick > tick) i--;
    return m[i].ms + (tick - m[i].tick) * m[i].tick_ms;
}

static uint32_t tick_of(const tempo *m, int n, double ms)
{
    int i = n - 1;
    while (i > 0 && m[i].ms > ms) i--;
    const long t = lround(m[i].tick + (ms - m[i].ms) / m[i].tick_ms);
    return t < 0 ? 0u : (uint32_t)t;
}

static double tick_ms_of(uint32_t bpm_bits, double beat_ticks)
{
    float bpm;
    memcpy(&bpm, &bpm_bits, sizeof bpm);
    return bpm > 1.0f && bpm < 10000.0f ? 60000.0 / (bpm * beat_ticks) : 0.0;
}

/* track t of the chart and its event count, 0 if there is none */
static uint32_t track_of(uint32_t chart, int t, uint32_t *n)
{
    const uint32_t tr = psp_read32(chart + CHART_TRACKS + 4u * (uint32_t)t);
    if (!psp_mem_ptr(tr, TRACK_COUNT + 4)) return 0;
    *n = psp_read32(tr + TRACK_COUNT);
    return *n <= 512 ? tr : 0;
}

/* before the notes move: the copies stay on their ticks, with the music */
static void split_keysounds(uint32_t chart)
{
    uint32_t *tr[64];
    for (int t = 0; t < 64; t++) tr[t] = (uint32_t *)psp_mem_ptr(psp_read32(chart + CHART_TRACKS + 4u * (uint32_t)t), ES_TRACK_WORDS * 4);
    const int n = es_keysounds_split(tr, g_bank);
    if (n < 0) psp_log("av_offset: no free track for some keysounds, they stay on the buttons\n");
    else if (n) psp_log("av_offset: %d keysounds play with the music\n", n);
}

/* A player has sound tables for tracks 0..20 only, picked by the word at +4 of each track's state (20 bytes each, from
 * +72). The chart's parse resets it, so it is written when the player starts. */
void es_av_player(uint32_t player)
{
    for (uint32_t t = 18; t < 64; t++)
        if (g_bank[t]) psp_write32(player + 72u + 20u * t + 4u, g_bank[t]);
}

void es_av_chart(uint32_t chart, int alone_bank)
{
    memset(g_bank, 0, sizeof g_bank);
    g_bank[18] = (uint8_t)alone_bank;       /* the calibration's metronome (calib.c); the split skips a track in use */
    if (g_music) split_keysounds(chart);
    if (!g_audio_ms) return;
    const double beat = psp_read32(chart + 8) >= 4 ? psp_read32(chart + 8) / 4 : 192;
    tempo map[64];
    int n_map = 1;
    map[0] = (tempo){ 0, 0, tick_ms_of(psp_read32(chart + ES_O_CHART_BPM_BITS), beat) };
    if (map[0].tick_ms <= 0) { psp_log("av_offset: no tempo in the chart, audio offset not applied\n"); return; }
    for (int t = 0; t < 64; t++) {
        uint32_t n, tr = track_of(chart, t, &n);
        for (uint32_t i = 0; tr && i < n; i++) {
            const uint32_t e = tr + 4 + i * 20;
            const double tms = (psp_read32(e + 4) & 0xFFu) == 5 ? tick_ms_of(psp_read32(e + 8), beat) : 0;
            if (tms <= 0) continue;
            if (n_map >= 64) { psp_log("av_offset: more than 63 tempo changes, the rest ignored\n"); continue; }
            const double at = psp_read32(e);
            int k = n_map++;
            while (k > 1 && map[k - 1].tick > at) { map[k] = map[k - 1]; k--; }
            map[k] = (tempo){ at, 0, tms };
        }
    }
    for (int i = 1; i < n_map; i++) map[i].ms = map[i - 1].ms + (map[i].tick - map[i - 1].tick) * map[i - 1].tick_ms;
    int moved = 0;
    for (int t = 1; t <= 16; t++) {                     /* the player's: side tracks and lanes. 17 is the music, 18+ sound alone */
        uint32_t n, tr = track_of(chart, t, &n);
        for (uint32_t i = 0; tr && i < n; i++) {
            const uint32_t e = tr + 4 + i * 20;
            if ((psp_read32(e + 4) & 0xFFu) != 1 || psp_read32(e + 16) == MOVED) continue;
            const uint32_t tick = psp_read32(e), dur = psp_read32(e + 12);
            const uint32_t at = tick_of(map, n_map, ms_of(map, n_map, tick) + g_audio_ms);
            const uint32_t end = tick_of(map, n_map, ms_of(map, n_map, (double)tick + dur) + g_audio_ms);
            psp_write32(e, at);
            psp_write32(e + 12, end > at ? end - at : 0);
            psp_write32(e + 16, MOVED);
            moved++;
        }
    }
    if (moved) psp_log("av_offset: %d notes moved %d ms\n", moved, g_audio_ms);
}

void ES_REAL(ES_FN_SCORE_DRAW)(void);
void ES_WRAP(ES_FN_SCORE_DRAW)(void)
{
    const uint32_t obj = psp_cpu.r[PSP_REG_A0];
    const double dur = g_video_ms || g_audio_ms ? as_double(read64(obj + ES_SCORE_OFF_TICK_MS)) : 0.0;
    if (!(dur > 0.001 && dur < 1000.0)) { es_lane_begin(obj); ES_REAL(ES_FN_SCORE_DRAW)(); es_lane_end(); return; }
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
        const double l = as_double(lane_elapsed) + (g_video_ms - g_audio_ms) / dur;    /* bar lines: not in the chart */
        memcpy(&bits, &l, sizeof bits);
        write64(lane + ES_LANE_OFF_ELAPSED, bits);
    }
    es_lane_begin(obj);
    ES_REAL(ES_FN_SCORE_DRAW)();
    es_lane_end();
    if (has_lane) write64(lane + ES_LANE_OFF_ELAPSED, lane_elapsed);
    psp_write32(obj + ES_SCORE_OFF_TICK, tick);
    write64(obj + ES_SCORE_OFF_ELAPSED, elapsed);
}
#else
void es_av_chart(uint32_t chart, int alone_bank) { (void)chart; (void)alone_bank; }
void es_av_player(uint32_t player) { (void)player; }
#endif
