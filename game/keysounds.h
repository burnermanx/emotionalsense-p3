/* keysounds.h -- "Keysounds: with the music" (--keysounds music, docs/av-offset.md): every keysound of the player's tracks
 * (1..16) plays alone, on an empty track of the 18..63 ones, at its own tick, and the note the judge keeps is silent.
 * Plain arrays (the guest is little-endian, like every host) so tests/test_keysounds.c can run it without a game. */
#pragma once

#include <stdint.h>
#include <string.h>

/* a track: {u32 id, 512 x 20-byte events, u32 0, u32 count}; an event: {tick, type | track << 8, data, duration, 0} */
#define ES_TRACK_WORDS 0xA02
#define ES_TRACK_N     0xA01             /* index of the count */
#define ES_NO_SOUND    0x407F0000u       /* an event's data: pan, volume, sound id 0 */
/* The 5th word of an event that plays alone on tracks 18..63: | the track whose sounds it uses. The game has sound tables
 * for tracks 0..20 only (es_av_player). It stays in the chart, which a Retry plays again without parsing it anew. */
#define ES_BANK_MARK   0x4B530000u

/* tr[t] is track t's words, NULL if there is none. One source track, one destination (a track has one voice: a new sound
 * cuts the previous one). A silent note is never copied, so a second call on the same chart (seek, resume) does nothing.
 * Returns the number of sounds moved out, -1 if a track found no destination (its notes keep their sound). */
static inline int es_keysounds_split(uint32_t *const tr[64])
{
    int moved = 0, dest = 18, full = 0;
    for (int t = 1; t <= 16; t++) {
        uint32_t *src = tr[t];
        if (!src || src[ES_TRACK_N] > 512) continue;
        const uint32_t n = src[ES_TRACK_N];
        uint32_t i = 0;
        while (i < n && !((src[2 + i * 5] & 0xFFu) == 1 && (src[3 + i * 5] & 0xFFFFu))) i++;
        if (i == n) continue;
        while (dest < 64 && (!tr[dest] || tr[dest][ES_TRACK_N])) dest++;
        if (dest == 64) { full = 1; continue; }
        uint32_t *to = tr[dest], o = 0;
        for (i = 0; i < n; i++) {
            uint32_t *e = src + 1 + i * 5;
            const uint32_t type = e[1] & 0xFFu;
            if (type != 4 && !(type == 1 && (e[2] & 0xFFFFu))) continue;      /* notes that sound, and volumes */
            memcpy(to + 1 + o * 5, e, 20);
            to[1 + o * 5 + 1] = type | (uint32_t)dest << 8;
            to[1 + o * 5 + 4] = ES_BANK_MARK | (uint32_t)t;
            o++;
            if (type == 1) { e[2] = ES_NO_SOUND; moved++; }
        }
        to[ES_TRACK_N] = o;
    }
    return full ? -1 : moved;
}
