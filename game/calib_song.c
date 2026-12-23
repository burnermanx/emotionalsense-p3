/* calib_song.c -- everything original in the calibration: the metronome, the test song and its 4-lane chart (synthesised
 * here, nothing of any game) and the statistics of the taps. No game headers: test_calib links it alone. */
#include "calib_song.h"

#include <math.h>
#include <stdlib.h>

#ifndef M_PI
#define M_PI 3.14159265358979323846
#endif

static const es_calib_note k_calib_chart[] = {
    /* Bars 1..4 (2000..10000 ms): steady quarter-note alternation */
    {  2000, 0,   0 }, {  2500, 1,   0 }, {  3000, 2,   0 }, {  3500, 3,   0 },
    {  4000, 0,   0 }, {  4500, 1,   0 }, {  5000, 2,   0 }, {  5500, 3,   0 },
    {  6000, 3,   0 }, {  6500, 2,   0 }, {  7000, 1,   0 }, {  7500, 0,   0 },
    {  8000, 0,   0 }, {  8500, 2,   0 }, {  9000, 1,   0 }, {  9500, 3,   0 },

    /* Bars 5..8 (10000..18000 ms): 8th-note runs & stairs */
    { 10000, 0,   0 }, { 10250, 1,   0 }, { 10500, 2,   0 }, { 11000, 3,   0 },
    { 11500, 2,   0 }, { 11750, 1,   0 }, { 12000, 0,   0 }, { 12500, 1,   0 },
    { 13000, 2,   0 }, { 13250, 3,   0 }, { 13500, 2,   0 }, { 13750, 1,   0 },
    { 14000, 0,   0 }, { 14500, 1,   0 }, { 15000, 2,   0 }, { 15500, 3,   0 },
    { 16000, 0,   0 }, { 16250, 2,   0 }, { 16500, 1,   0 }, { 16750, 3,   0 },
    { 17000, 2,   0 }, { 17500, 0,   0 },

    /* Bars 9..12 (18000..26000 ms): double chords (tests multi-touch & keyboard) */
    { 18000, 0,   0 }, { 18000, 3,   0 }, { 18500, 1,   0 }, { 19000, 2,   0 },
    { 19500, 1,   0 }, { 19500, 2,   0 }, { 20000, 0,   0 }, { 20000, 2,   0 },
    { 20500, 3,   0 }, { 21000, 1,   0 }, { 21000, 3,   0 }, { 21500, 0,   0 },
    { 22000, 0,   0 }, { 22000, 3,   0 }, { 22500, 1,   0 }, { 22500, 2,   0 },
    { 23000, 0,   0 }, { 23500, 1,   0 }, { 24000, 2,   0 }, { 24000, 3,   0 },
    { 24500, 1,   0 }, { 25000, 0,   0 }, { 25000, 3,   0 }, { 25500, 2,   0 },

    /* Bars 13..16 (26000..32000 ms): short hold notes & finale */
    { 26000, 0, 500 }, { 26500, 3,   0 }, { 27000, 1, 500 }, { 27500, 2,   0 },
    { 28000, 0,   0 }, { 28500, 1,   0 }, { 29000, 2,   0 }, { 29500, 3,   0 },
    { 30000, 0,   0 }, { 30000, 3,   0 }, { 30500, 1,   0 }, { 30500, 2,   0 },
    { 31000, 0,   0 }, { 31500, 3,   0 }, { 32000, 1,   0 }, { 32000, 2,   0 },
};

const es_calib_note *es_calib_chart(int *n)
{
    *n = (int)(sizeof k_calib_chart / sizeof k_calib_chart[0]);
    return k_calib_chart;
}

int es_calib_beat(double ms, int early_ms) { return (int)floor((ms + early_ms) / ES_CALIB_BEAT_MS); }

static int cmp_int(const void *a, const void *b) { return *(const int *)a - *(const int *)b; }

static int median_sorted(const int *a, int n)
{
    if (n & 1) return a[n / 2];
    const int s = a[n / 2 - 1] + a[n / 2];
    return s >= 0 ? (s + 1) / 2 : (s - 1) / 2;
}

/* Median of the taps after dropping those further than max(45, 2.5 MAD) from the first median; 0 with fewer than 4. */
int es_calib_median(const int *samples, int n, int *median)
{
    int a[64], dev[64], m = 0;
    for (int i = 0; i < n && m < 64; i++) a[m++] = samples[i];
    if (m < 4) return 0;
    qsort(a, (size_t)m, sizeof *a, cmp_int);
    const int first = median_sorted(a, m);
    for (int i = 0; i < m; i++) dev[i] = abs(a[i] - first);
    qsort(dev, (size_t)m, sizeof *dev, cmp_int);
    int limit = median_sorted(dev, m) * 5 / 2;
    if (limit < 45) limit = 45;
    int k = 0;
    for (int i = 0; i < m; i++) if (abs(a[i] - first) <= limit) a[k++] = a[i];   /* still sorted */
    *median = median_sorted(a, k >= 3 ? k : m);
    return 1;
}

static int16_t clamp_s16(float v) {
    if (v > 32767.0f) return 32767;
    if (v < -32767.0f) return -32767;
    return (int16_t)v;
}

static float hash_noise(uint64_t idx) {
    uint64_t x = idx * 6364136223846793005ull + 1442695040888963407ull;
    x ^= x >> 33;
    return (float)((int32_t)(x >> 40)) * (1.0f / 8388608.0f);
}

void es_calib_click(int16_t *out, int frames, uint64_t sample_pos) {
    const uint64_t beat_samples = (uint64_t)(ES_CALIB_SR / 2); /* 22050 = 500 ms */
    for (int i = 0; i < frames; i++) {
        uint64_t s = sample_pos + (uint64_t)i;
        uint64_t beat_idx = s / beat_samples;
        uint64_t in_beat = s % beat_samples;
        float v = 0.0f;
        if (in_beat < 1800u) {
            float t = (float)in_beat / (float)ES_CALIB_SR;
            float f = (beat_idx % 4u == 0u) ? 1760.0f : 1174.66f;
            float env = expf(-t * 140.0f);
            v = sinf(2.0f * (float)M_PI * f * t) * env * 18000.0f;
        }
        int16_t sv = clamp_s16(v);
        out[2 * i] = sv;
        out[2 * i + 1] = sv;
    }
}

void es_calib_song(int16_t *out, int frames, uint64_t sample_pos) {
    /* Cm7 -> Abmaj7 -> Fm7 -> G7 chord progression (4 bars per cycle) */
    static const float k_bass[4] = { 65.41f, 51.91f, 43.65f, 49.00f };
    static const float k_arp[4][4] = {
        { 261.63f, 311.13f, 392.00f, 466.16f },
        { 207.65f, 261.63f, 311.13f, 392.00f },
        { 174.61f, 207.65f, 261.63f, 311.13f },
        { 196.00f, 246.94f, 293.66f, 349.23f },
    };
    const uint64_t beat_samples = (uint64_t)(ES_CALIB_SR / 2);     /* 500 ms */
    const uint64_t eighth_samples = beat_samples / 2u;                 /* 250 ms */
    const uint64_t count_in_samples = beat_samples * 4u;               /* 2000 ms */
    const uint64_t end_samples = (uint64_t)ES_CALIB_SONG_MS * ES_CALIB_SR / 1000u;

    for (int i = 0; i < frames; i++) {
        uint64_t s = sample_pos + (uint64_t)i;
        float l = 0.0f, r = 0.0f;

        if (s < count_in_samples) {
            uint64_t in_beat = s % beat_samples;
            if (in_beat < 1600u) {
                float t = (float)in_beat / (float)ES_CALIB_SR;
                float c = sinf(2.0f * (float)M_PI * 1318.5f * t) * expf(-t * 140.0f) * 14000.0f;
                l += c;
                r += c;
            }
        } else if (s < end_samples) {
            uint64_t ms_s = s - count_in_samples;
            uint64_t beat_idx = ms_s / beat_samples;
            uint64_t in_beat = ms_s % beat_samples;
            uint64_t in_eighth = ms_s % eighth_samples;
            int bar = (int)((beat_idx / 4u) % 4u);
            int beat_in_bar = (int)(beat_idx % 4u);
            int eighth_in_bar = (int)((ms_s / eighth_samples) % 8u);

            /* Kick on every beat */
            if (in_beat < 9000u) {
                float tb = (float)in_beat / (float)ES_CALIB_SR;
                float f = 46.0f + 115.0f * expf(-tb * 38.0f);
                float k = sinf(2.0f * (float)M_PI * f * tb) * expf(-tb * 14.0f) * 9000.0f;
                l += k; r += k;
            }
            /* Snare on beats 2 & 4 */
            if ((beat_in_bar == 1 || beat_in_bar == 3) && in_beat < 6000u) {
                float tb = (float)in_beat / (float)ES_CALIB_SR;
                float sn = (hash_noise(s) * 0.65f + sinf(2.0f * (float)M_PI * 185.0f * tb) * 0.35f) *
                           expf(-tb * 24.0f) * 5200.0f;
                l += sn; r += sn;
            }
            /* Crisp hi-hat on 8ths */
            if (in_eighth < 1800u) {
                float te = (float)in_eighth / (float)ES_CALIB_SR;
                float hh = hash_noise(s * 3u + 1u) * expf(-te * 95.0f) * ((eighth_in_bar & 1) ? 2400.0f : 1400.0f);
                l += hh * 0.9f; r += hh * 1.1f;
            }
            /* Pulsing synth bass */
            {
                float te = (float)in_eighth / (float)ES_CALIB_SR;
                float tt = (float)ms_s / (float)ES_CALIB_SR;
                float bf = k_bass[bar];
                float bass = (sinf(2.0f * (float)M_PI * bf * tt) + 0.35f * sinf(4.0f * (float)M_PI * bf * tt)) *
                             expf(-te * 6.0f) * 4200.0f;
                l += bass; r += bass;
            }
            /* Stereo arpeggio synth */
            {
                float te = (float)in_eighth / (float)ES_CALIB_SR;
                float tt = (float)ms_s / (float)ES_CALIB_SR;
                float af = k_arp[bar][eighth_in_bar & 3];
                float arp = sinf(2.0f * (float)M_PI * af * tt) * expf(-te * 9.0f) * 2600.0f;
                float pan = (eighth_in_bar & 1) ? 0.65f : 1.0f;
                l += arp * pan;
                r += arp * (1.65f - pan);
            }
        }

        out[2 * i] = clamp_s16(l);
        out[2 * i + 1] = clamp_s16(r);
    }
}
