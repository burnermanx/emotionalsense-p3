/* calib.h -- guided audio/video calibration inside a real stage of the game (round 69, docs/calibration.md). */
#pragma once

#include <stdint.h>

enum { ES_CAL_OFF, ES_CAL_INTRO, ES_CAL_LOADING, ES_CAL_RUNNING, ES_CAL_LEAVING, ES_CAL_RESULT };
enum { ES_CAL_AUDIO, ES_CAL_VIDEO, ES_CAL_TEST };

typedef struct {
    int state, stage;
    int done, total;          /* taps counted / wanted (audio, video) */
    int audio_ms, video_ms;   /* candidates */
    int has_audio, has_video; /* measured in this run */
    int test_taps, test_err;  /* hits of the test stage and their average error */
    int sel;                  /* result screen: 0 save, 1 cancel */
} es_calib_view;

int es_calib_available(void);              /* this edition has the addresses */
void es_calib_set_root(const char *root);  /* where launcher.json is */
void es_calib_request(void);               /* open when the title is next read */
int es_calib_active(void);
void es_calib_open(void);
/* The pad as the game would see it, while the calibration is on; returns what the game sees. */
uint32_t es_calib_filter(uint32_t btns, int esc, int on_title);
void es_calib_tick(void);                  /* once a vblank */
/* Frame `pos` of the music stream was just decoded into dst: the calibration's sound replaces it. `delay` is the ATRAC3+
 * encoder delay in samples, which this port plays as part of the music (a PSP skips it): the calibration's sound has to sit
 * just as late as the song's own, or the difference goes into the measured offset. */
void es_calib_atrac(uint32_t pos, int frames, int channels, uint32_t delay, int16_t *dst);
void es_calib_get_view(es_calib_view *v);
void es_calib_select(int sel);               /* result screen, by touch: 0 save, 1 cancel */
