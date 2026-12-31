/* The bytes of the game's own OPTION values at the start of SD.BIN, written back in place (the options screen). */
#ifndef ES_SDBIN_H
#define ES_SDBIN_H
#include <stdint.h>
#define ES_SDBIN_N 8

typedef struct {
    long size;                   /* of SD.BIN when the screen opened; 0: no file */
    uint8_t file[ES_SDBIN_N];    /* its first bytes then */
    uint8_t ram[ES_SDBIN_N];     /* the game's block then */
} es_sdbin;

void es_sdbin_open(es_sdbin *s, const char *path, const uint8_t ram[ES_SDBIN_N]);
/* Writes the bytes of `now` that differ from the block at open. Returns how many; -1 refused (nothing written) because
 * the file is not the one read at open. No file: 0. */
int es_sdbin_commit(es_sdbin *s, const char *path, const uint8_t now[ES_SDBIN_N]);
#endif
