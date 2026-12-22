#undef NDEBUG
#include "../atrac_skip.h"
#include <assert.h>

int main(void)
{
    /* made-up chunk: total 100000, offset 3000, offset + 184 */
    const uint8_t fact[12] = { 0xA0, 0x86, 1, 0,  0xB8, 0x0B, 0, 0,  0x70, 0x0C, 0, 0 };
    assert(es_atrac_skip(fact, 12) == 3368);        /* one whole frame dropped, the first delivery has 4096 - 3368 = 728 */
    assert(es_atrac_skip(fact, 8) == 3368);
    assert(es_atrac_skip(fact, 4) == 0);
    return 0;
}
