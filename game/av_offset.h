/* av_offset.h -- audio/video offsets in ms (--audio-offset, --video-offset; round 67, docs/av-offset.md). */
#pragma once

#include <stdint.h>

#define ES_AUDIO_OFFSET_MIN (-200)
#define ES_AUDIO_OFFSET_MAX 300
#define ES_VIDEO_OFFSET_MIN (-200)
#define ES_VIDEO_OFFSET_MAX 200

/* Whole milliseconds in range; NULL or "" is 0, anything else logs and is 0. */
void es_av_offset_set(const char *audio, const char *video);
/* The offsets in use, and new ones at once (the calibration). */
void es_av_offset_get(int *audio_ms, int *video_ms);
void es_av_offset_apply(int audio_ms, int video_ms);

/* Around the sound player's start (guest_patches.c): es_av_start_before reads the registers and the accumulator before the
 * original runs, es_av_start_after writes the offset (new song) or keeps the pending delay (resume). */
typedef struct { uint32_t obj; uint64_t accum; int resume, play; } es_av_start;
es_av_start es_av_start_before(int in_play);
void es_av_start_after(es_av_start s);
