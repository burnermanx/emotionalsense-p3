#undef NDEBUG
#include "../keysounds.h"
#include <assert.h>

static uint32_t mem[64][ES_TRACK_WORDS];

static void put(int t, uint32_t tick, uint32_t type, uint32_t data)
{
    uint32_t *e = mem[t] + 1 + mem[t][ES_TRACK_N]++ * 5;
    e[0] = tick; e[1] = type | (uint32_t)t << 8; e[2] = data; e[3] = 6;
}

int main(void)
{
    uint32_t *tr[64];
    uint8_t bank[64] = {0};
    for (int t = 0; t < 64; t++) tr[t] = mem[t];
    put(3, 0, 4, 100); put(3, 10, 1, 0x40400007u); put(3, 20, 1, ES_NO_SOUND); put(3, 30, 1, 0x40400008u);
    put(4, 5, 1, ES_NO_SOUND);                     /* nothing to sound: takes no destination */
    put(5, 7, 1, 0x40400009u);
    put(18, 0, 1, 1);                              /* taken */
    assert(es_keysounds_split(tr, bank) == 3);
    assert(bank[19] == 3 && bank[20] == 5 && !bank[18] && !bank[21]);
    assert(mem[19][ES_TRACK_N] == 3 && mem[20][ES_TRACK_N] == 1 && mem[21][ES_TRACK_N] == 0);
    assert((mem[19][1 + 1] & 0xFF) == 4 && mem[19][1 + 5] == 10 && mem[19][1 + 5 + 2] == 0x40400007u);
    assert(mem[19][1 + 5 + 1] == (1u | 19u << 8) && mem[19][1 + 10] == 30 && mem[20][1 + 2] == 0x40400009u);
    assert(mem[3][1 + 5 + 2] == ES_NO_SOUND && mem[3][1 + 5] == 10 && mem[3][ES_TRACK_N] == 4);
    assert(es_keysounds_split(tr, bank) == 0 && mem[19][ES_TRACK_N] == 3 && mem[21][ES_TRACK_N] == 0);
    for (int t = 18; t < 64; t++) tr[t] = NULL;    /* no destination: the note keeps its sound */
    put(6, 1, 1, 0x40400001u);
    assert(es_keysounds_split(tr, bank) == -1 && mem[6][1 + 2] == 0x40400001u);
    return 0;
}
