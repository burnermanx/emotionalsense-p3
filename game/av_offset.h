/* av_offset.h -- audio/video offsets in ms (--audio-offset, --video-offset; round 67, docs/av-offset.md). */
#pragma once

#include <stdint.h>

#define ES_AUDIO_OFFSET_MIN (-200)
#define ES_AUDIO_OFFSET_MAX 500
#define ES_VIDEO_OFFSET_MIN (-200)
#define ES_VIDEO_OFFSET_MAX 200

/* Whole milliseconds in range; NULL or "" is 0, anything else logs and is 0. */
void es_av_offset_set(const char *audio, const char *video);
/* The offsets in use, and new ones at once (the calibration). */
void es_av_offset_get(int *audio_ms, int *video_ms);
void es_av_offset_apply(int audio_ms, int video_ms);

/* "buttons" (the original, default; NULL or "" too) or "music": the keysounds play alone, on time (keysounds.h). */
void es_keysounds_set(const char *s);

/* The chart is parsed and the judge's note list about to be built (calib.c's wrap): applies keysounds and the audio offset.
 * alone_bank: the track whose sounds ALONE_TRACK (18) plays, 0 if the chart was not rewritten. */
void es_av_chart(uint32_t chart, int alone_bank);
/* A sound player is starting on that chart: points the tracks above 17 to the sounds they play. */
void es_av_player(uint32_t player);
