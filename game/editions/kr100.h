/* Guest addresses and struct offsets the host uses in one edition of DJMAX Portable 3: KR 1.00 (ULKS46236,
 * APP_VER 01.00). Facts about the code, found with scripts/edition_study (docs/editions.md); nothing here is
 * game content. Every other edition has its own file with the same names; the build picks one (-DES_EDITION).
 *
 * ES_FN_*: the functions the host wraps (guest_patches.c, speed.c, score.c). Bare hex digits, no 0x: the build reads
 * these lines to make the --wrap list, and the code pastes them into psp_func_<addr>. */

#define ES_EDITION_KEY "kr100"

/* The glyph rules of the button styles (Xbox, Steam Deck, Switch): a list of psp_glyph_rule rows, included by game/hle_djmax.c */
#define ES_GLYPH_RULES_INC "editions/kr100_glyphs.inc"

/* Which face button the game itself confirms with in its menus (KR 1.00: circle, 0; the US builds: cross, 1). The host's
 * confirm option is the player's wish; the circle/cross swap on the pad value is on when the two differ. */
#define ES_NATIVE_CONFIRM_CROSS 0

/* ---- wrapped guest functions ---- */
#define ES_FN_PACK_LOAD      0007F438   /* texture pack / resident package loader */
#define ES_FN_UMD_CHECK_LOG  00061270   /* the anti-copy check's log formatter */
#define ES_FN_PLAYER_LEVEL   000547F0   /* the unlock lock: the player level query */
#define ES_FN_SOUND_START_A  00077124   /* the sound player starts: Respect sets the speed */
#define ES_FN_CHART_PARSED   00077C8C   /* the chart is parsed, the judge list not yet built (calibration) */
#define ES_FN_SCENE_REQUEST  00016398   /* requestScene(app, id, ...): every scene change goes through it (calibration redirects it) */
#define ES_SONG_LIST         0x00134B88u  /* the song list: 12-byte entries, {u16 song, u8 difficulty, u8 0}; its index (u16) at +1214 */
#define ES_FN_SOUND_START_B  0007718C
#define ES_FN_MESSAGE        0000163C   /* window message: the unlock notices */
#define ES_FN_PLAY_MARK      00054EF4   /* "this chart has a play mark" */
#define ES_FN_LEVELUP_SHOW   00040914  /* (dialog, on): starts or ends the level up dialog of the result screen */
#define ES_FN_HAS_PATTERN    00055EF4   /* "the song has this pattern" */
#define ES_FN_AES_BLOCK      00081294   /* the AES block decrypt (native replacement) */
#define ES_FN_JUDGE_INIT     0001B40C   /* judge initialisation: Respect forgets the Fever steps */
#define ES_FN_LANE_UP        00017E90   /* lane speed one step up */
#define ES_FN_LANE_DOWN      00017F04   /* lane speed one step down */
#define ES_FN_LIST_DRAW      0002D320   /* the song list's draw (speed overlay) */
#define ES_FN_LIST_BADGE     0002D618   /* the list's badge */
#define ES_FN_LIST_INPUT     0006D234   /* the list's input */
#define ES_FN_EFFECT_STEP    00059AC4   /* effector menu: index of the new speed */
#define ES_FN_GET_SCORE      000552C4   /* getScore(db, style, song, difficulty) */
#define ES_FN_SET_NUMBER     00042064   /* setNumber(obj, value, digits, slot, ...) */
#define ES_FN_SCORE_DRAW     00020B44   /* draw of the score player's notes and bar lines (audio/video offsets) */
#define ES_FN_LANE_RECT      0006DCD4   /* draws one textured rectangle(texture, {x0,y0,x1,y1}, uv, colour) */
#define ES_FN_LANE_NOTE      000198A4   /* draws one short note(lane, track, f64 ticks from now) */
#define ES_FN_GU_GETMEM      0009BA54   /* sceGuGetMemory */

/* ---- the score player (the judge object): audio/video offsets ---- */
#define ES_RA_SOUND_RESUME   0x000771A4u  /* return address of the resume's call to SOUND_START_A */
#define ES_SCORE_OFF_ACCUM   16u          /* double: clock ms not yet turned into ticks */
#define ES_SCORE_OFF_TICK_MS 24u          /* double: ms of one tick */
#define ES_SCORE_OFF_ELAPSED 40u          /* double: tick with its fraction, where the notes are drawn */
#define ES_SCORE_OFF_TICK    48u          /* u32: current tick */
#define ES_LANE_OFF_ELAPSED  0x1920u      /* lane: its copy of the elapsed ticks (bar lines) */
/* the lane's calls to ES_FN_LANE_RECT (exact notes, lane.c): return addresses */
#define ES_RA_LANE_SPRITE    0x00018710u  /* in the sprite draw, called ... */
#define ES_RA_LANE_NOTE      0x00019AE4u  /* ... by the note draw */
#define ES_RA_LANE_BAR       0x00018690u  /* a bar line */
#define ES_RA_LANE_BARS      0x00018E98u  /* the first call of each round of the bar line loop */
#define ES_RA_LANE_HOLD      0x00019EACu  /* a long note: its far end; the body, the near end and the side track piece are 0xAC, 0x160 and 0x1F4 after */

/* ---- globals (.data/.bss) ---- */
#define ES_SONG_TABLE      0x00130EC8u  /* 100 songs x 5 styles x 3 levels x 10 bytes */
#define ES_MODE_TABLE      0x00134960u  /* [5 modes][3 stages] {song id, difficulty} */
#define ES_ITEM_BITS       0x001349A4u  /* 271 ownership bits, 9 words */
#define ES_ITEM_KEYS       0x00138E00u  /* per-word XOR key, read from the module */
#define ES_PLAY_MODE_BYTE  0x00130E5Cu
#define ES_STYLE_BYTE      0x00130E5Du  /* options struct 0x130E58 +5: 0 4T, 1 6T, 2 3.2T, 3 4.2T, 4 6.2T */
#define ES_SPEED_BYTE      0x00130E62u
#define ES_APP_PTR         0x000C8B30u  /* pointer to the scene machine */
#define ES_SCENE_WORD      0x0805E874u  /* where the scene id lands with the 1.00 data */
#define ES_TITLE_CLASS     0x000CAB7Cu
#define ES_TITLE_SUB_OPTION  5u           /* the title object's sub-state (+0x10) while the game's OPTION is open */
#define ES_AES_TD          0x000C4648u  /* the game's own AES tables */
#define ES_AES_S           0x000C3548u
#define ES_UMD_FMT_LO      0x000B9A00u  /* the anti-copy check's format strings */
#define ES_UMD_FMT_HI      0x000B9D00u

/* ---- code addresses (return addresses and call targets) ---- */
#define ES_CALL_DEQUE_ERASE   0x000B11FCu   /* deque::erase(out, pos) */
#define ES_CALL_PACK_REMOVE   0x0006E1F4u
#define ES_RA_LEVEL_A         0x00027CBCu   /* player level queried by the 4.2T gate */
#define ES_RA_LEVEL_B         0x0002D7B0u
#define ES_RA_ITEM_MSG_A      0x000413A8u   /* "you got an item" notices */
#define ES_RA_ITEM_MSG_B      0x0004321Cu
#define ES_RA_ITEM_MSG_C      0x0004326Cu
#define ES_RA_UNLOCK_MSG_A    0x000413FCu   /* unlock notices */
#define ES_RA_UNLOCK_MSG_B    0x0004142Cu
#define ES_RA_PATTERN_MSG_A   0x000430DCu   /* "new HD / SS pattern" */
#define ES_RA_PATTERN_MSG_B   0x000430FCu
#define ES_RA_MSG_PROBE       0x00043028u
#define ES_RA_SONG_START_A    0x00020580u   /* 0x20578: judge initialisation */
#define ES_RA_SONG_START_B    0x000210D4u   /* 0x210CC: judge restart (retry) */
#define ES_RA_FEVER_UP_A      0x000255C0u   /* Fever x4 / x5 speed the lane up */
#define ES_RA_FEVER_UP_B      0x000255F0u
#define ES_RA_FEVER_DOWN_A    0x0002456Cu   /* the Fever's scroll back, six call sites */
#define ES_RA_FEVER_DOWN_B    0x00024580u
#define ES_RA_FEVER_DOWN_C    0x00025184u
#define ES_RA_FEVER_DOWN_D    0x000251A4u
#define ES_RA_FEVER_DOWN_E    0x0002531Cu
#define ES_RA_FEVER_DOWN_F    0x0002533Cu
#define ES_RA_LIST_L          0x00030DF0u   /* after the list's "L pressed?" test */
#define ES_RA_LIST_R          0x00030EA4u   /* after the "R pressed?" test */
#define ES_RA_EFF_UP          0x000312F0u
#define ES_RA_EFF_DOWN        0x00031188u
#define ES_RA_SCORE_PANEL     0x000319F8u   /* getScore called by the song select panel */
#define ES_RA_SCORE_RESULT    0x00043F78u   /* getScore called by the result screen */
#define ES_RA_NUMBER_RESULT   0x00043C7Cu   /* setNumber of the result screen's score */

/* ---- struct offsets ---- */
#define ES_O_SCENE_JUDGE      0xCu      /* scene -> judge */
#define ES_O_CHART_BPM_BITS   0xCu      /* chart: the first tempo (float bits) */
#define ES_O_CHART_BPM_END    0x14u     /* readable up to here */
#define ES_O_JUDGE_BPM        0x20u
#define ES_O_JUDGE_LANE       0x55Cu    /* judge -> lane */
#define ES_O_JUDGE_LANE_END   0x560u
#define ES_O_JUDGE_SCORE_CNT  0x810u    /* judge: note count (u16) */
#define ES_O_JUDGE_SCORE_SUM  0x814u    /* judge: weight sum (u32) */
#define ES_O_JUDGE_SCORE_END  0x818u
#define ES_O_LANE_LINE        0x12B0u   /* lane: judgement line */
#define ES_O_LANE_LINE_END    0x12B4u
#define ES_O_LANE_TARGET      0x1940u   /* lane: speed target */
#define ES_O_LANE_SPEED       0x1944u   /* lane: speed in use */
#define ES_O_LANE_END         0x1948u
#define ES_O_FEVER_AUTO       0x148u    /* judge's Fever: auto-fever flag */
#define ES_O_FEVER_END        0x14Cu

/* poke_resolve paths: "*addr+off*" reads a pointer */
#define ES_PATH_JUDGE         "*0xC8B30+0*+0xC*"
#define ES_PATH_FEVER         "*0xC8B30+0*+0xC*+0x564*"

/* The speed overlay's geometry (round 57), in 480x272 units. Measured on the list and the pause menu of every edition (the art is the
 * same in all six): pill = {x to search the box's bright top edge from, that edge's row, patch top row, patch bottom row};
 * es_patch = {x0, y0, x1, y1, clean left col, clean right col, signature x1, x2, row, min brightness, max brightness of the clean columns}; rect = what the overlay reads. */
#define ES_UI_PILL_LIST        391, 15, 15, 27
#define ES_UI_PILL_PAUSE       134, 141, 141, 153
#define ES_UI_PILL_LIST_RECT   327, 14, 456, 30
#define ES_UI_PILL_PAUSE_RECT  70, 140, 200, 156
#define ES_UI_BADGE_DIGIT      { 11, 214, 38, 229, 10, 39, 9, 40, 206, 190, 90 }
#define ES_UI_BADGE_CAP        { 12, 205, 38, 211, 11, 39, 9, 40, 206, 190, 90 }
#define ES_UI_BADGE_RECT       8, 204, 42, 231
