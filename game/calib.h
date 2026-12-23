/* calib.h -- guided audio/video calibration inside a real stage of the game (round 69, docs/calibration.md). */
#pragma once

#include <stdint.h>

enum { ES_CAL_OFF, ES_CAL_HUB, ES_CAL_INTRO, ES_CAL_LOADING, ES_CAL_RUNNING, ES_CAL_LEAVING, ES_CAL_RESULT };
enum { ES_CAL_AUDIO, ES_CAL_VIDEO, ES_CAL_TEST };
enum { ES_CAL_HUB_FULL, ES_CAL_HUB_AUDIO, ES_CAL_HUB_VIDEO, ES_CAL_HUB_TEST, ES_CAL_HUB_ZERO, ES_CAL_HUB_EXIT };
enum { ES_CAL_RES_AUDIO, ES_CAL_RES_VIDEO, ES_CAL_RES_TEST, ES_CAL_RES_MENU, ES_CAL_RES_SAVE, ES_CAL_RES_DISCARD };
enum { ES_CAL_NOT_MEASURED, ES_CAL_MEASURED, ES_CAL_TOO_FEW };

/* The menu and result screens, in 480x272 units: what draw_calib draws is what es_exit_touch hits. */
#define ES_CAL_ROWS      6
#define ES_CAL_ROW_H     22.0f
#define ES_CAL_ROW_Y(i)  (80.0f + (float)(i) * ES_CAL_ROW_H)   /* the row's centre */
/* the result's two value rows: -5 -1 <value> +1 +5, each at the centre of a target 34 units wide */
#define ES_CAL_X_M5      258.0f
#define ES_CAL_X_M1      292.0f
#define ES_CAL_X_VALUE   342.0f
#define ES_CAL_X_P1      392.0f
#define ES_CAL_X_P5      426.0f
#define ES_CAL_X_HALF    17.0f

typedef struct {
    int state, stage;
    int done, total;          /* taps counted / wanted (audio, video) */
    int audio_ms, video_ms;   /* candidates */
    int has_audio, has_video; /* ES_CAL_NOT_MEASURED, MEASURED, TOO_FEW */
    int test_taps, test_err;  /* hits of the test stage and their average error */
    int row;                  /* the menu's or the result screen's cursor */
} es_calib_view;

int es_calib_available(void);              /* this edition has the addresses */
void es_calib_set_root(const char *root);  /* where launcher.json is */
void es_calib_set_ms(const char *ms);      /* the memory stick folder: whether there is a save yet */
void es_calib_request(void);               /* open when the title is next read */
int es_calib_active(void);
void es_calib_open(void);
/* The pad as the game would see it, while the calibration is on; returns what the game sees. */
uint32_t es_calib_filter(uint32_t btns, int esc, int on_title);
void es_calib_tick(void);                  /* once a vblank */
/* `frames` samples of the music, from its sample `at`, were just decoded into dst: the calibration's sound replaces them. */
void es_calib_atrac(uint32_t at, int frames, int channels, int16_t *dst);
void es_calib_get_view(es_calib_view *v);
void es_calib_select(int row);               /* by touch: the cursor of the menu or result screen */
