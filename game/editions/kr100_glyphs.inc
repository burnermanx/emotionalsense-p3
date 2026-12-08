/* Glyph rules of this edition (included by game/hle_djmax.c into an array of psp_glyph_rule).
 * Numbers only: texture key, size, the rectangle of one symbol, the symbol it shows, quarter turns. See the comment above
 * k_glyph_rules in hle_djmax.c and docs/buttons.md. */
    /* key                 w    h    x    y   gw  gh  sym  rot */
    { 0x0fba947c8ba1f2b9ull, 512, 256, 379, 146, 18, 18, 'o', 0 },  /* PLAY MODE SELECT */
    { 0x0fba947c8ba1f2b9ull, 512, 256, 320, 146, 18, 18, 'x', 0 },
    { 0x3e86e26d5d754018ull, 128, 128,   1,  75, 18, 18, 'o', 0 },  /* menu glyph strip */
    { 0x3e86e26d5d754018ull, 128, 128,  22,  75, 18, 18, 'x', 0 },
    { 0x3e86e26d5d754018ull, 128, 128,  43,  75, 18, 18, 's', 0 },
    { 0x3e86e26d5d754018ull, 128, 128,  64,  75, 18, 18, 't', 0 },
    { 0x43176e9e394d6759ull, 512, 256, 445, 233, 18, 19, 'o', 0 },  /* RESULT "OK" */
    { 0x665bed80d6445bb0ull, 256, 256, 207,  27, 18, 18, 'o', 0 },  /* "Cancel / OK" bar */
    { 0x665bed80d6445bb0ull, 256, 256, 143,  27, 18, 18, 'x', 0 },
    { 0x66d76c818fc78d8aull, 256, 256, 230,  87, 18, 18, 'o', 3 },  /* Yes / No */
    { 0x66d76c818fc78d8aull, 256, 256, 230, 147, 18, 18, 'x', 3 },
    { 0x6df8e6862296785dull, 128,  64,  21,  45, 18, 18, 'o', 0 },  /* YES NO / CANCEL OK */
    { 0x6df8e6862296785dull, 128,  64,   1,  45, 18, 18, 'x', 0 },
    { 0x93b1446194f40cc3ull, 256, 256, 128,  38, 18, 18, 'o', 0 },  /* song list: Studio / Cancel / OK / Effector */
    { 0x93b1446194f40cc3ull, 256, 256,  68,  38, 18, 18, 'x', 0 },
    { 0x93b1446194f40cc3ull, 256, 256,   2,  38, 18, 18, 's', 0 },
    { 0x93b1446194f40cc3ull, 256, 256,   2,  77, 18, 18, 't', 0 },
    { 0x838fa5df9271e5a5ull, 256, 256,   1,  40, 18, 18, 'x', 0 },  /* Cancel / OK / SP.Mission */
    { 0x838fa5df9271e5a5ull, 256, 256,  61,  40, 18, 18, 'o', 0 },
    { 0x838fa5df9271e5a5ull, 256, 256, 172,  40, 18, 18, 's', 0 },
    { 0x838fa5df9271e5a5ull, 256, 256,   2,  63, 18, 18, 't', 0 },
    { 0x838fa5df9271e5a5ull, 256, 256,  80,  63, 18, 18, 't', 0 },
    { 0x92a108fbcd642f11ull, 128,  64, 109,   1, 18, 18, 'x', 0 },  /* a column of three */
    { 0x92a108fbcd642f11ull, 128,  64, 109,  21, 18, 18, 'o', 0 },
    { 0x92a108fbcd642f11ull, 128,  64, 109,  41, 18, 18, 't', 0 },
    { 0x3537fbb8378a7b0eull, 256, 256, 181, 146, 18, 18, 'x', 1 },
    { 0x3537fbb8378a7b0eull, 256, 256, 181, 206, 18, 18, 'o', 1 },
    /* Button pills (round 36b): the text box inside each pill, sym S START, E SELECT, l / r shoulders. The pill's
     * own shape and gradient stay; only the word is replaced (scripts/find_glyphs.py pills). */
    { 0xa8fb042a8b1754dbull, 128,  32,   8,   4, 32,  7, 'E', 0 },  /* song list: SELECT Change Trax */
    { 0x3ddbb8a994b8c554ull, 256, 256,  20,   5, 15,  9, 'l', 0 },  /* speed pill LB / RB: list header, pause menu */
    { 0x3ddbb8a994b8c554ull, 256, 256, 138,   5, 15,  9, 'r', 0 },
    { 0x48fb00810c9356e7ull, 256, 128,  19,   7, 15,  9, 'l', 0 },
    { 0x48fb00810c9356e7ull, 256, 128, 137,   7, 15,  9, 'r', 0 },
    { 0xbf62771857f976e0ull, 256, 128,  19,   7, 15,  9, 'l', 0 },
    { 0xbf62771857f976e0ull, 256, 128, 137,   7, 15,  9, 'r', 0 },
