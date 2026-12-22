/* calib.c -- audio/video calibration (round 69, docs/calibration.md). Three stages in a real 4T stage of the game, entered and
 * left by the host: (1) tap on the metronome: the audio offset; (2) tap when a note reaches the line, in silence: the video
 * offset; (3) play a test song with both, then save or cancel.
 *
 * Nothing of the game is replaced on disk. In memory, while a stage is on: the parsed chart's notes are rewritten before the
 * game builds its note list, the decoded frames of the song's music are overwritten with calib_song.c (so the metronome takes
 * exactly the path the music takes), life is held full and every scene change the stage asks for goes back to the title, so the
 * result screen (and with it any save) is never reached. */
#include "edition.h"
#include "calib.h"
#include "calib_song.h"
#include "av_offset.h"
#include "opt_json.h"

#include <psprecomp/cpu.h>
#include <psprecomp/hle.h>
#include <psprecomp/log.h>
#include <psprecomp/mem.h>

#include <math.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int es_opt_applied(const char *key, int value);   /* exit_dialog.c */

static atomic_int g_state, g_stage, g_request;
static char g_root[1100];

void es_calib_set_root(const char *root) { snprintf(g_root, sizeof g_root, "%s", root); }
void es_calib_request(void) { atomic_store(&g_request, 1); }
int es_calib_active(void) { return atomic_load(&g_state) != ES_CAL_OFF; }

#ifdef ES_FN_CHART_PARSED

#define PAD_SELECT  0x0001u
#define PAD_START   0x0008u
#define PAD_RIGHT   0x0020u
#define PAD_LEFT    0x0080u
#define PAD_TAP     0xF3F0u   /* arrows, L, R, triangle, circle, cross, square */
#define PAD_CONFIRM (ES_NATIVE_CONFIRM_CROSS ? 0x4000u : 0x2000u)
#define PAD_CANCEL  (ES_NATIVE_CONFIRM_CROSS ? 0x2000u : 0x4000u)

#define SCENE_TITLE 1u
#define SCENE_PLAY  3u
#define SCENE_NONE  11u       /* app+8: no scene change asked for */
#define CALIB_SONG  0x12u     /* any song every edition has: its chart and music are replaced */

#define WARMUP      4         /* beats before the first counted tap */
#define MEASURE     16        /* counted taps */
#define AUDIO_BEATS 64        /* the audio stage gives up after these */
#define VIDEO_BEATS (WARMUP + MEASURE + 4)

static int g_old_audio, g_old_video, g_audio, g_video, g_has_audio, g_has_video;
static int g_samples[MEASURE], g_n, g_last_beat;
static int g_test_taps, g_test_sum, g_sel;
static int g_chart_done, g_leave_to, g_leave_vb;
static double g_delay_ms;              /* where the music's content sits in its stream (es_calib_atrac) */
static uint64_t g_sound_t0;            /* when sample 0 of the stage's stream was decoded; only the test aid reads it */
static uint32_t g_prev;
static struct { int valid; uint8_t mode, style; uint32_t entry; uint16_t index; } g_saved;

static uint32_t app(void) { return psp_read32(ES_APP_PTR); }
static uint32_t scene(void) { return app() ? psp_read32(app() + 4) : 0; }

int es_calib_available(void) { return 1; }

/* the judge of the running stage, 0 outside one */
static uint32_t judge(void)
{
    if (scene() != SCENE_PLAY) return 0;
    const uint32_t s = psp_read32(app());
    const uint32_t j = s ? psp_read32(s + ES_O_SCENE_JUDGE) : 0;
    return j && psp_mem_ptr(j + 0x800u, 4) ? j : 0;
}

static double read_double(uint32_t a)
{
    uint64_t u = psp_read32(a) | (uint64_t)psp_read32(a + 4) << 32;
    double d;
    memcpy(&d, &u, sizeof d);
    return d;
}

/* the judgment's own clock in ms (the one a note is judged on) */
static double judge_ms(uint32_t j) { return read_double(j + ES_SCORE_OFF_ELAPSED) * read_double(j + ES_SCORE_OFF_TICK_MS); }

/* ---- the chart ------------------------------------------------------------------------------------------------------------
 * chart = *judge: +0xC the tempo, +0x1C 64 pointers to tracks; a track is {u32 id, 512 x 20-byte events, u32 0, u32 count};
 * an event is {tick, type | track << 8, data, duration, 0}; 192 ticks a beat; type 1 is a note. */
#define CHART_TRACKS 0x1Cu
#define TRACK_COUNT  0x2804u
#define BGM_TRACK    17
static const int k_lane_track[4] = { 6, 7, 10, 11 };

static void put_note(uint32_t track, int t, double tick_ms, int ms, int hold_ms)
{
    const uint32_t n = psp_read32(track + TRACK_COUNT);
    if (n >= 512) return;
    const uint32_t e = track + 4u + n * 20u;
    psp_write32(e, (uint32_t)lround(ms / tick_ms));
    psp_write32(e + 4, 1u | (uint32_t)t << 8);
    psp_write32(e + 8, 0x407F0000u);                                  /* no keysound */
    psp_write32(e + 12, hold_ms ? (uint32_t)lround(hold_ms / tick_ms) : 6u);
    psp_write32(e + 16, 0);
    psp_write32(track + TRACK_COUNT, n + 1);
}

static void write_chart(uint32_t chart, int stage)
{
    float tempo;
    const uint32_t bits = psp_read32(chart + ES_O_CHART_BPM_BITS);
    memcpy(&tempo, &bits, sizeof tempo);
    if (!(tempo > 30.0f && tempo < 1000.0f)) { psp_log("calib: no tempo in the chart\n"); return; }
    const double tick_ms = 60000.0 / (tempo * 192.0);
    for (int t = 0; t < 64; t++) {
        const uint32_t tr = psp_read32(chart + CHART_TRACKS + 4u * (uint32_t)t);
        if (t == BGM_TRACK || !psp_mem_ptr(tr, TRACK_COUNT + 4)) continue;
        const uint32_t n = psp_read32(tr + TRACK_COUNT);
        uint32_t o = 0;
        for (uint32_t i = 0; i < n && n <= 512; i++) {                /* drop the song's notes, keep the rest */
            if ((psp_read32(tr + 8 + i * 20) & 0xFFu) == 1) continue;
            for (int k = 0; k < 5; k++) psp_write32(tr + 4 + o * 20 + k * 4, psp_read32(tr + 4 + i * 20 + k * 4));
            o++;
        }
        psp_write32(tr + TRACK_COUNT, o);
    }
    uint32_t tr[4];
    for (int l = 0; l < 4; l++) {
        tr[l] = psp_read32(chart + CHART_TRACKS + 4u * (uint32_t)k_lane_track[l]);
        if (!psp_mem_ptr(tr[l], TRACK_COUNT + 4)) return;
    }
    if (stage == ES_CAL_VIDEO) {
        for (int b = WARMUP; b < VIDEO_BEATS; b++) put_note(tr[1], k_lane_track[1], tick_ms, b * ES_CALIB_BEAT_MS, 0);
    } else if (stage == ES_CAL_TEST) {
        int n;
        const es_calib_note *c = es_calib_chart(&n);
        for (int i = 0; i < n; i++) put_note(tr[c[i].lane], k_lane_track[c[i].lane], tick_ms, c[i].time_ms, c[i].hold_ms);
    }
    psp_log("calib: chart of stage %d written (tempo %.3f)\n", stage, tempo);
}

void ES_REAL(ES_FN_CHART_PARSED)(void);
void ES_WRAP(ES_FN_CHART_PARSED)(void)
{
    if (atomic_load(&g_state) == ES_CAL_LOADING) {
        const uint32_t chart = psp_read32(psp_cpu.r[PSP_REG_A0]);
        if (psp_mem_ptr(chart, CHART_TRACKS + 64 * 4)) { write_chart(chart, atomic_load(&g_stage)); g_chart_done = 1; }
    }
    ES_REAL(ES_FN_CHART_PARSED)();
}

/* every scene change goes through here: a stage only ever goes back to the title (no result screen, no save) */
void ES_REAL(ES_FN_SCENE_REQUEST)(void);
void ES_WRAP(ES_FN_SCENE_REQUEST)(void)
{
    const int st = atomic_load(&g_state);
    if ((st == ES_CAL_LOADING || st == ES_CAL_RUNNING || st == ES_CAL_LEAVING) && scene() == SCENE_PLAY) {
        psp_log("calib: scene %u asked for, going to the title\n", psp_cpu.r[PSP_REG_A1]);
        psp_cpu.r[PSP_REG_A1] = SCENE_TITLE;
    }
    ES_REAL(ES_FN_SCENE_REQUEST)();
}

void es_calib_atrac(uint32_t pos, int frames, int channels, uint32_t delay, int16_t *dst)
{
    const int st = atomic_load(&g_state);
    if ((st != ES_CAL_LOADING && st != ES_CAL_RUNNING && st != ES_CAL_LEAVING) || !g_chart_done || channels != 2) return;
    if (delay > 8192) delay = 0;                                      /* not the padding of a whole stream */
    g_delay_ms = delay * 1000.0 / ES_CALIB_SR;
    if (pos == 0) g_sound_t0 = psp_clock_us();
    uint64_t at = (uint64_t)pos * (uint64_t)frames;
    memset(dst, 0, (size_t)frames * 4);
    const int stage = atomic_load(&g_stage);
    if (st == ES_CAL_LEAVING || stage == ES_CAL_VIDEO) return;
    if (at < delay) {                                                 /* silence until the music's own first sample */
        const uint64_t quiet = delay - at;
        if (quiet >= (uint64_t)frames) return;
        dst += quiet * 2; frames -= (int)quiet; at = 0;
    } else at -= delay;
    if (stage == ES_CAL_AUDIO) es_calib_click(dst, frames, at);
    else es_calib_song(dst, frames, at);
}

/* ---- the flow ------------------------------------------------------------------------------------------------------------- */

/* What the stage needs in the game's session (CLASSIC 4T, the calibration's song) and what was there before. */
static void session_set(void)
{
    const uint32_t idx = ES_SONG_LIST + 1214u;
    g_saved.mode = psp_read8(ES_PLAY_MODE_BYTE);
    g_saved.style = psp_read8(ES_STYLE_BYTE);
    g_saved.entry = psp_read32(ES_SONG_LIST);
    g_saved.index = (uint16_t)(psp_read8(idx) | psp_read8(idx + 1) << 8);
    g_saved.valid = 1;
    psp_write8(ES_PLAY_MODE_BYTE, 0);
    psp_write8(ES_STYLE_BYTE, 0);
    psp_write32(ES_SONG_LIST, 0x00010000u | CALIB_SONG);
    psp_write8(idx, 0);
    psp_write8(idx + 1, 0);
}

static void session_restore(void)
{
    if (!g_saved.valid) return;
    const uint32_t idx = ES_SONG_LIST + 1214u;
    psp_write8(ES_PLAY_MODE_BYTE, g_saved.mode);
    psp_write8(ES_STYLE_BYTE, g_saved.style);
    psp_write32(ES_SONG_LIST, g_saved.entry);
    psp_write8(idx, (uint8_t)g_saved.index);
    psp_write8(idx + 1, (uint8_t)(g_saved.index >> 8));
    g_saved.valid = 0;
}

static void start_stage(void)
{
    if (scene() != SCENE_TITLE || psp_read32(app() + 8) != SCENE_NONE) return;   /* the title is in a transition: press again */
    session_set();
    const int test = atomic_load(&g_stage) == ES_CAL_TEST;
    es_av_offset_apply(test ? g_audio : 0, test ? g_video : 0);
    g_n = 0; g_last_beat = -1; g_chart_done = 0; g_test_taps = 0; g_test_sum = 0;
    atomic_store(&g_state, ES_CAL_LOADING);
    psp_write32(app() + 8, SCENE_PLAY);
    psp_log("calib: stage %d\n", atomic_load(&g_stage));
}

/* Out of the stage, then to `to` (ES_CAL_OFF, INTRO or RESULT). The player's offsets are back at once. */
static void leave(int to)
{
    es_av_offset_apply(g_old_audio, g_old_video);
    g_leave_to = to;
    g_leave_vb = 0;
    atomic_store(&g_state, ES_CAL_LEAVING);
    if (scene() != SCENE_PLAY && psp_read32(app() + 8) == SCENE_PLAY) psp_write32(app() + 8, SCENE_NONE);   /* not taken yet */
    else if (scene() == SCENE_PLAY) psp_write32(app() + 8, SCENE_TITLE);
}

static void close_calib(void)
{
    es_av_offset_apply(g_old_audio, g_old_video);
    atomic_store(&g_state, ES_CAL_OFF);
    psp_log("calib: closed\n");
}

static void cancel(void)
{
    psp_log("calib: cancelled\n");
    const int st = atomic_load(&g_state);
    if (st == ES_CAL_LOADING || st == ES_CAL_RUNNING) leave(ES_CAL_OFF);
    else if (st == ES_CAL_LEAVING) g_leave_to = ES_CAL_OFF;
    else close_calib();
}

void es_calib_open(void)
{
    if (es_calib_active()) return;
    es_av_offset_get(&g_old_audio, &g_old_video);
    g_audio = g_old_audio; g_video = g_old_video;
    g_has_audio = g_has_video = 0; g_sel = 0; g_prev = 0xFFFFFFFFu;
    atomic_store(&g_stage, ES_CAL_AUDIO);
    atomic_store(&g_state, ES_CAL_INTRO);
    psp_log("calib: opened (audio %d ms, video %d ms)\n", g_audio, g_video);
}

static void save(void)
{
    char v[16];
    int failed = !g_root[0];
    g_old_audio = g_audio; g_old_video = g_video;
    if (!failed) {
        snprintf(v, sizeof v, "%d", g_audio);
        failed = es_json_set_raw(g_root, "audio_offset", v) != 0;
        snprintf(v, sizeof v, "%d", g_video);
        failed |= es_json_set_raw(g_root, "video_offset", v) != 0;
    }
    es_opt_applied("audio_offset", g_audio);
    es_opt_applied("video_offset", g_video);
    psp_log("calib: %s audio_offset=%d video_offset=%d\n", failed ? "NOT saved (used until the game closes)" : "saved", g_audio, g_video);
}

static void finish_stage(void)
{
    const int stage = atomic_load(&g_stage);
    int med = 0;
    if (stage == ES_CAL_AUDIO && es_calib_median(g_samples, g_n, &med)) {
        g_audio = med < ES_AUDIO_OFFSET_MIN ? ES_AUDIO_OFFSET_MIN : med > ES_AUDIO_OFFSET_MAX ? ES_AUDIO_OFFSET_MAX : med;
        g_has_audio = 1;
    }
    if (stage == ES_CAL_VIDEO && es_calib_median(g_samples, g_n, &med)) {
        g_video = med < ES_VIDEO_OFFSET_MIN ? ES_VIDEO_OFFSET_MIN : med > ES_VIDEO_OFFSET_MAX ? ES_VIDEO_OFFSET_MAX : med;
        g_has_video = 1;
    }
    psp_log("calib: stage %d done: taps %d audio_ms %d video_ms %d test %d/%d ms\n", stage, g_n, g_audio, g_video, g_test_taps,
            g_test_taps ? g_test_sum / g_test_taps : 0);
    if (stage == ES_CAL_TEST) leave(ES_CAL_RESULT);
    else { atomic_store(&g_stage, stage + 1); leave(ES_CAL_INTRO); }
}

/* one tap at `ms` on the judgment clock */
static void tap(double ms)
{
    const int stage = atomic_load(&g_stage);
    if (stage == ES_CAL_TEST) {
        int n, best = 141;
        const es_calib_note *c = es_calib_chart(&n);
        for (int i = 0; i < n; i++) {
            const int d = (int)lround(ms - c[i].time_ms);
            if (abs(d) < abs(best)) best = d;
        }
        if (abs(best) <= 140) { g_test_taps++; g_test_sum += best; }
        return;
    }
    /* a tap on sound comes the music's own delay plus the latency after the beat: the window starts there (150 ms early to
     * 350 late); the video one is +-250 */
    const int beat = stage == ES_CAL_AUDIO ? es_calib_beat(ms - g_delay_ms, 150) : es_calib_beat(ms, 250);
    if (beat < WARMUP || beat == g_last_beat || g_n >= MEASURE || (stage == ES_CAL_VIDEO && beat >= VIDEO_BEATS)) return;
    g_last_beat = beat;
    g_samples[g_n] = (int)lround(ms - beat * ES_CALIB_BEAT_MS);
    psp_log("calib: tap %d error %d ms\n", g_n, g_samples[g_n]);
    g_n++;
}

/* Test aid: ES_CALIB_AUTOTAP=<audio ms>[,<video ms>] is a player that reacts that late. It presses a button, through the same
 * path as a real one, by the clock of the sound being decoded (not the judgment's): the audio stage <audio ms> after each
 * click is heard, the video stage <video ms> after each note is due, the test stage <audio ms> after each note of the song is
 * heard. A right measurement therefore reads back delay + <audio ms>, <video ms>, and about 0 of test error. */
static int autotap(void)
{
    static int on = -1, late_a, late_v, next, last_stage = -1;
    static uint64_t last_t0;
    if (on < 0) {
        const char *e = getenv("ES_CALIB_AUTOTAP");
        on = e && sscanf(e, "%d,%d", &late_a, &late_v) >= 1;
    }
    if (!on) return 0;
    const int stage = atomic_load(&g_stage);
    if (stage != last_stage || g_sound_t0 != last_t0) { next = 0; last_stage = stage; last_t0 = g_sound_t0; }
    int n = 1 << 20;
    const es_calib_note *c = stage == ES_CAL_TEST ? es_calib_chart(&n) : NULL;
    if (next >= n) return 0;
    const double late = stage == ES_CAL_VIDEO ? late_v : g_delay_ms + late_a;
    if ((psp_clock_us() - g_sound_t0) / 1000.0 < (c ? c[next].time_ms : next * ES_CALIB_BEAT_MS) + late) return 0;
    next++;
    return 1;
}

uint32_t es_calib_filter(uint32_t btns, int esc, int on_title)
{
    if (atomic_load(&g_state) == ES_CAL_OFF) {
        if (on_title && atomic_exchange(&g_request, 0)) es_calib_open();
        return btns;
    }
    if (atomic_load(&g_state) == ES_CAL_RUNNING && autotap()) btns |= 0x4000u;
    const uint32_t rising = btns & ~g_prev;
    g_prev = btns;
    const int st = atomic_load(&g_state), stage = atomic_load(&g_stage);
    if (st == ES_CAL_INTRO) {
        if (esc || (rising & PAD_CANCEL)) cancel();
        else if (rising & PAD_CONFIRM) start_stage();
    } else if (st == ES_CAL_RESULT) {
        if (rising & (PAD_LEFT | PAD_RIGHT)) g_sel ^= 1;
        if (esc || (rising & PAD_CANCEL)) cancel();
        else if (rising & PAD_CONFIRM) { if (!g_sel) save(); close_calib(); }
    } else if (esc || (rising & (PAD_START | PAD_SELECT))) {
        cancel();
    } else if (st == ES_CAL_RUNNING) {
        const uint32_t j = judge();
        if (j && (rising & PAD_TAP)) tap(judge_ms(j));
        if (stage == ES_CAL_TEST) return btns & ~(PAD_START | PAD_SELECT);   /* played for real */
    }
    return 0;
}

void es_calib_tick(void)
{
    const int st = atomic_load(&g_state);
    if (st == ES_CAL_LOADING) {
        const uint32_t j = judge();
        if (j && g_chart_done && psp_read8(j + 36u)) atomic_store(&g_state, ES_CAL_RUNNING);
    } else if (st == ES_CAL_RUNNING) {
        const uint32_t j = judge();
        if (!j) { leave(ES_CAL_OFF); return; }                    /* something else left the stage */
        psp_write32(j + 0x7FCu, 0x42C80000u);                     /* life stays full: no game over */
        const double ms = judge_ms(j);
        const int stage = atomic_load(&g_stage);
        if (atomic_load(&g_state) != ES_CAL_RUNNING) return;
        if ((stage != ES_CAL_TEST && g_n >= MEASURE) ||
            ms >= (stage == ES_CAL_AUDIO ? AUDIO_BEATS * ES_CALIB_BEAT_MS
                   : stage == ES_CAL_VIDEO ? VIDEO_BEATS * ES_CALIB_BEAT_MS : ES_CALIB_SONG_MS))
            finish_stage();
    } else if (st == ES_CAL_LEAVING) {
        if (scene() == SCENE_TITLE && psp_read32(app() + 8) == SCENE_NONE) {
            session_restore();
            if (g_leave_to == ES_CAL_OFF) close_calib();
            else { g_prev = 0xFFFFFFFFu; atomic_store(&g_state, g_leave_to); }
        } else if (scene() == SCENE_PLAY && ++g_leave_vb % 60 == 0 && psp_read32(app() + 8) == SCENE_NONE) {
            psp_write32(app() + 8, SCENE_TITLE);                  /* asked for while the stage was being built */
        }
    }
}

void es_calib_select(int sel) { g_sel = sel; }

void es_calib_get_view(es_calib_view *v)
{
    v->state = atomic_load(&g_state);
    v->stage = atomic_load(&g_stage);
    v->done = g_n; v->total = MEASURE;
    v->audio_ms = g_audio; v->video_ms = g_video;
    v->has_audio = g_has_audio; v->has_video = g_has_video;
    v->test_taps = g_test_taps; v->test_err = g_test_taps ? g_test_sum / g_test_taps : 0;
    v->sel = g_sel;
}

#else   /* an edition without the addresses: no calibration (the options row is not there) */

int es_calib_available(void) { return 0; }
void es_calib_open(void) {}
uint32_t es_calib_filter(uint32_t btns, int esc, int on_title) { (void)esc; (void)on_title; return btns; }
void es_calib_tick(void) {}
void es_calib_atrac(uint32_t pos, int frames, int channels, uint32_t delay, int16_t *dst) { (void)pos; (void)frames; (void)channels; (void)delay; (void)dst; }
void es_calib_get_view(es_calib_view *v) { memset(v, 0, sizeof *v); }
void es_calib_select(int sel) { (void)sel; }

#endif
