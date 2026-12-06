/* Glyph rules of jp (round 49): the Japan disc's atlases. Layout of the KR atlases under other keys (two keys are the KR's own), with the JP
 * text widths: a slot that sits more than 1 texel from the US/KR slot is moved by the measured difference. JP confirms with circle, like KR,
 * and the symbols are in the KR slots. Found by scripts/find_glyphs.py catalog and pills on a texture dump of the JP disc (--templates: the KR
 * strip texture). Numbers only. There is no Yes / No atlas at the title in JP (the mode dialog has no buttons: 70af93199691ff7a). */
    /* key                 w    h    x    y   gw  gh  sym  rot */
    { 0xa578b5b1476459d8ull, 512, 256, 381, 146, 18, 18, 'o', 0 },  /* PLAY MODE SELECT */
    { 0xa578b5b1476459d8ull, 512, 256, 320, 146, 18, 18, 'x', 0 },
    { 0xd809c33e550642fbull, 128, 128,   1,  75, 18, 18, 'o', 0 },  /* menu glyph strip */
    { 0xd809c33e550642fbull, 128, 128,  22,  75, 18, 18, 'x', 0 },
    { 0xd809c33e550642fbull, 128, 128,  43,  75, 18, 18, 's', 0 },
    { 0xd809c33e550642fbull, 128, 128,  64,  75, 18, 18, 't', 0 },
    { 0xf83ee9684490f39aull, 512, 256, 445, 233, 18, 19, 'o', 0 },  /* RESULT "OK" */
    { 0xdaf8517b87a816cdull, 256, 256, 203,  27, 18, 18, 'o', 0 },  /* "Cancel / OK" bar */
    { 0xdaf8517b87a816cdull, 256, 256, 143,  27, 18, 18, 'x', 0 },
    { 0x6df8e6862296785dull, 128,  64,  21,  45, 18, 18, 'o', 0 },  /* YES NO / CANCEL OK (the KR texture itself) */
    { 0x6df8e6862296785dull, 128,  64,   1,  45, 18, 18, 'x', 0 },
    { 0x34a6610113c739b0ull, 256, 256, 128,  38, 18, 18, 'o', 0 },  /* song list: Studio / Cancel / OK / Effector */
    { 0x34a6610113c739b0ull, 256, 256,  63,  38, 18, 18, 'x', 0 },
    { 0x34a6610113c739b0ull, 256, 256,   2,  38, 18, 18, 's', 0 },
    { 0x34a6610113c739b0ull, 256, 256,   2,  77, 18, 18, 't', 0 },
    { 0x5d2027d605ac81e2ull, 256, 256,   1,  40, 18, 18, 'x', 0 },  /* Cancel / OK / SP.Mission */
    { 0x5d2027d605ac81e2ull, 256, 256,  61,  40, 18, 18, 'o', 0 },
    { 0x5d2027d605ac81e2ull, 256, 256, 164,  40, 18, 18, 's', 0 },
    { 0x5d2027d605ac81e2ull, 256, 256,   2,  63, 18, 18, 't', 0 },
    { 0x5d2027d605ac81e2ull, 256, 256,  80,  63, 18, 18, 't', 0 },
    { 0x92a108fbcd642f11ull, 128,  64, 109,   1, 18, 18, 'x', 0 },  /* a column of three (the KR texture itself) */
    { 0x92a108fbcd642f11ull, 128,  64, 109,  21, 18, 18, 'o', 0 },
    { 0x92a108fbcd642f11ull, 128,  64, 109,  41, 18, 18, 't', 0 },
    { 0xc02f37f2be33abf4ull, 256, 256, 181, 146, 18, 18, 'x', 1 },  /* option dialog (turned) */
    { 0xc02f37f2be33abf4ull, 256, 256, 181, 209, 18, 18, 'o', 1 },
    /* Button pills: the text box inside each pill, as in kr100_glyphs.inc. The speed pill (list header, pause menu) reads L / R as in the PSN build. */
    { 0xd63743f7d353a8bfull, 128,  32,   8,   4, 32,  7, 'E', 0 },  /* song list: SELECT Change Trax */
    { 0x02abb1336968ad36ull, 256, 256,  20,   5, 15,  9, 'l', 0 },
    { 0x02abb1336968ad36ull, 256, 256, 138,   5, 15,  9, 'r', 0 },
    { 0x8c84f4b9b48992a2ull, 256, 128,  19,   7, 15,  9, 'l', 0 },
    { 0x8c84f4b9b48992a2ull, 256, 128, 137,   7, 15,  9, 'r', 0 },
    { 0xbf62771857f976e0ull, 256, 128,  19,   7, 15,  9, 'l', 0 },
    { 0xbf62771857f976e0ull, 256, 128, 137,   7, 15,  9, 'r', 0 },
