/* calib_song.h -- the calibration's own sound, chart and tap statistics (round 69). */
#pragma once

#include <stdint.h>

#define ES_CALIB_SR      44100
#define ES_CALIB_BEAT_MS 500
#define ES_CALIB_SONG_MS 34000

typedef struct {
    int time_ms;   /* hit time from the start of the song */
    int lane;      /* 0..3 */
    int hold_ms;   /* 0: a tap note */
} es_calib_note;

const es_calib_note *es_calib_chart(int *n);

/* 16-bit stereo at 44.1 kHz from sample `pos` of the song: the metronome alone, or the test song. */
void es_calib_click(int16_t *out, int frames, uint64_t pos);
void es_calib_song(int16_t *out, int frames, uint64_t pos);

/* The beat a tap at `ms` belongs to when it may come up to `early_ms` before it. */
int es_calib_beat(double ms, int early_ms);
int es_calib_median(const int *samples, int n, int *median);
