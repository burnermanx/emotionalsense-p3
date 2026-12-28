/* The write-back of the OPTION bytes into SD.BIN: only the changed bytes, and nothing when the file is not the one read. */
#include "../sdbin.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

#define P "test_sdbin.tmp"
static void put(const uint8_t *d, size_t n) { FILE *f = fopen(P, "wb"); assert(f); assert(fwrite(d, 1, n, f) == n); fclose(f); }
static void get(uint8_t *d, size_t n) { FILE *f = fopen(P, "rb"); assert(f); assert(fread(d, 1, n, f) == n); assert(fgetc(f) == EOF); fclose(f); }

int main(void) {
    uint8_t file[32], out[32], ram[ES_SDBIN_N], now[ES_SDBIN_N];
    for (int i = 0; i < 32; i++) file[i] = (uint8_t)(i + 1);
    es_sdbin s;
    put(file, 32);
    memcpy(ram, file, sizeof ram); ram[6] = 99;          /* the game's RAM differs from the file in a byte nobody changes */
    es_sdbin_open(&s, P, ram);
    memcpy(now, ram, sizeof now);
    assert(es_sdbin_commit(&s, P, now) == 0);
    now[1] = 0; now[4] = 2;
    assert(es_sdbin_commit(&s, P, now) == 2);
    get(out, 32);
    file[1] = 0; file[4] = 2;
    assert(!memcmp(out, file, 32));                      /* byte 6 kept the file's value */
    now[1] = 1;                                          /* a second commit in the same opening */
    assert(es_sdbin_commit(&s, P, now) == 1);
    file[1] = 1;
    file[2] = 77; put(file, 32);                         /* someone else wrote the file */
    now[1] = 2;
    assert(es_sdbin_commit(&s, P, now) == -1);
    get(out, 32); assert(!memcmp(out, file, 32));
    es_sdbin_open(&s, P, ram);
    put(file, 31);                                       /* another size */
    assert(es_sdbin_commit(&s, P, now) == -1);
    get(out, 31); assert(!memcmp(out, file, 31));
    remove(P);
    es_sdbin_open(&s, P, ram);                           /* no file: nothing is created */
    assert(es_sdbin_commit(&s, P, now) == 0);
    assert(!fopen(P, "rb"));
    puts("sdbin: ok");
    return 0;
}
