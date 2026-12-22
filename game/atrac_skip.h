/* atrac_skip.h -- where the music starts inside an ATRAC3+ stream (round 70, docs/calibration.md). */
#pragma once

#include <stdint.h>

/* Decoded samples before the first one a PSP delivers, from the RIFF 'fact' chunk payload: the encoder's offset (second word;
 * in the 12-byte form the third word minus 184, the same value) plus the codec's 368. Behaviour as in PPSSPP's sceAtrac
 * (ParseWaveAT3 + Atrac2), read for reference. 0 when the chunk does not say. */
static inline uint32_t es_atrac_skip(const uint8_t *fact, uint32_t size)
{
    if (size < 8) return 0;
    const uint8_t *p = fact + (size >= 12 ? 8 : 4);
    const uint32_t off = p[0] | p[1] << 8 | p[2] << 16 | (uint32_t)p[3] << 24;
    return (size >= 12 ? off - 184u : off) + 368u;
}
