/* The statistics of the calibration's taps and its chart (game/calib_song.c). */
#undef NDEBUG
#include "../calib_song.h"

#include <assert.h>
#include <stdlib.h>

int main(void)
{
    const int samples[] = { 42, 46, 44, 240, 45, 43, -180, 47, 45, 44 };
    int med = 0;
    assert(es_calib_median(samples, 10, &med) && med >= 44 && med <= 45);
    med = 99;
    assert(!es_calib_median(samples, 3, &med) && med == 99);

    /* a late tap keeps its sign over the whole audio range (280 ms must not read as -220) */
    for (int lat = -100; lat <= 300; lat += 20) {
        int s[8];
        for (int i = 0; i < 8; i++) {
            const double t = (4 + i) * ES_CALIB_BEAT_MS + lat + (i % 3 - 1) * 15;
            s[i] = (int)(t - es_calib_beat(t, 150) * ES_CALIB_BEAT_MS);
        }
        assert(es_calib_median(s, 8, &med) && abs(med - lat) <= 15);
    }

    int n = 0;
    const es_calib_note *notes = es_calib_chart(&n);
    assert(n >= 40 && n < 500);
    for (int i = 0; i < n; i++) {
        assert(notes[i].lane >= 0 && notes[i].lane < 4 && notes[i].time_ms < ES_CALIB_SONG_MS);
        assert(i == 0 || notes[i].time_ms >= notes[i - 1].time_ms);
    }
    int16_t pcm[512 * 2];
    es_calib_click(pcm, 512, 0);
    assert(pcm[20] != 0);
    es_calib_click(pcm, 512, ES_CALIB_SR / 2 - 512);       /* just before the next beat */
    for (int i = 0; i < 1024; i++) assert(pcm[i] == 0);
    return 0;
}
