/* jp: Japan disc 1.01 (ULJM05836, DISC_VERSION 1.01, APP_VER 01.00). Same names as kr100.h; written by scripts/edition_study/s13_table.py
 * from us200.h through the signature match of s3_match.py with us200 as the reference, then reviewed by hand.
 * Facts about the code (addresses, offsets); nothing here is game content. Each line says how it was matched. */


#define ES_EDITION_KEY "jp"

/* The glyph rules of the button styles (Xbox, Steam Deck, Switch): a list of psp_glyph_rule rows, included by game/hle_djmax.c */
#define ES_GLYPH_RULES_INC "editions/jp_glyphs.inc"


/* Which face button the game itself confirms with in its menus (KR 1.00: circle, 0; the US builds: cross, 1). The host's
 * confirm option is the player's wish; the circle/cross swap on the pad value is on when the two differ. */
#define ES_NATIVE_CONFIRM_CROSS 0   /* measured: the menus confirm with circle like KR (the routes that press circle at the title pass with no swap) */

/* ---- wrapped guest functions ---- */
#define ES_FN_PACK_LOAD      00080490  /* texture pack / resident package loader [JP: match from us200: unique] */
#define ES_FN_UMD_CHECK_LOG  000621C4  /* the anti-copy check's log formatter [JP: match from us200: unique] */
#define ES_FN_PLAYER_LEVEL   00055334  /* the unlock lock: the player level query [JP: match from us200: unique] */
#define ES_FN_SOUND_START_A  000780E8  /* the sound player starts: Respect sets the speed [JP: match from us200: unique] */
#define ES_FN_CHART_PARSED   00078C50
#define ES_FN_SCENE_REQUEST  00016598
#define ES_SONG_LIST         0x00136790u
#define ES_FN_SOUND_START_B  00078150  /* JP: the jal target of JP 0x1FED8, the counterpart of PSN 0x1F738 (jal 0x77C78); the match's order pick 0x78148 is the other stub. Only traces */
#define ES_FN_MESSAGE        00001674  /* window message: the unlock notices [JP: match from us200: unique] */
#define ES_FN_PLAY_MARK      00055A38  /* "this chart has a play mark" [JP: match from us200: context, 1.0] */
#define ES_FN_LEVELUP_SHOW   00041008  /* (dialog, on): starts or ends the level up dialog of the result screen */
#define ES_FN_HAS_PATTERN    00056A7C  /* "the song has this pattern" [JP: match from us200: unique] */
#define ES_FN_AES_BLOCK      000822C8  /* the AES block decrypt (native replacement) [JP: match from us200: unique] */
#define ES_FN_JUDGE_INIT     0001B690  /* judge initialisation: Respect forgets the Fever steps [JP: match from us200: similar, 1.0] */
#define ES_FN_LANE_UP        000180F0  /* lane speed one step up [JP: match from us200: unique] */
#define ES_FN_LANE_DOWN      00018164  /* lane speed one step down [JP: match from us200: unique] */
#define ES_FN_LIST_DRAW      0002D904  /* the song list's draw (speed overlay) [JP: match from us200: unique] */
#define ES_FN_LIST_BADGE     0002DBFC  /* the list's badge [JP: match from us200: unique] */
#define ES_FN_LIST_INPUT     0006E188  /* the list's input [JP: match from us200: unique] */
#define ES_FN_EFFECT_STEP    0005A8C0  /* effector menu: index of the new speed [JP: match from us200: unique] */
#define ES_FN_GET_SCORE      00055E08  /* getScore(db, style, song, difficulty) [JP: match from us200: context, 1.0] */
#define ES_FN_SET_NUMBER     0004276C  /* setNumber(obj, value, digits, slot, ...) [JP: match from us200: unique] */
#define ES_FN_SCORE_DRAW     00020EF4   /* draw of the score player's notes and bar lines [match from kr100: unique] */
#define ES_FN_LANE_RECT      0006EC28   /* draws one textured rectangle(texture, {x0,y0,x1,y1}, uv, colour) */
#define ES_FN_LANE_NOTE      00019B28   /* draws one short note(lane, track, f64 ticks from now) */
#define ES_FN_GU_GETMEM      0009CA94   /* sceGuGetMemory */

/* ---- the score player (the judge object): audio/video offsets ---- */
#define ES_RA_SOUND_RESUME   0x00078168u  /* return address of the resume's call to SOUND_START_A [match from kr100: unique, call context ok] */
#define ES_SCORE_OFF_ACCUM   16u          /* double: clock ms not yet turned into ticks */
#define ES_SCORE_OFF_TICK_MS 24u          /* double: ms of one tick */
#define ES_SCORE_OFF_ELAPSED 40u          /* double: tick with its fraction, where the notes are drawn */
#define ES_SCORE_OFF_TICK    48u          /* u32: current tick */
#define ES_LANE_OFF_ELAPSED  0x1920u      /* lane: its copy of the elapsed ticks (bar lines) */
/* the lane's calls to ES_FN_LANE_RECT (exact notes, lane.c): return addresses */
#define ES_RA_LANE_SPRITE    0x00018994u  /* in the sprite draw, called ... */
#define ES_RA_LANE_NOTE      0x00019D68u  /* ... by the note draw */
#define ES_RA_LANE_BAR       0x00018914u  /* a bar line */
#define ES_RA_LANE_BARS      0x0001911Cu  /* the first call of each round of the bar line loop */
#define ES_RA_LANE_HOLD      0x0001A130u  /* a long note: its far end; the body, the near end and the side track piece are 0xAC, 0x160 and 0x1F4 after */

/* ---- globals (.data/.bss) ---- */
#define ES_SONG_TABLE        0x00132AD0u  /* 100 songs x 5 styles x 3 levels x 10 bytes [JP: match from us200: unique] */
#define ES_MODE_TABLE        0x00136568u  /* [5 modes][3 stages] {song id, difficulty} [JP: match from us200: unique(shift), shift +0x840, 78/78 nearby refs] */
#define ES_ITEM_BITS         0x001365ACu  /* 271 ownership bits, 9 words [JP: match from us200: unique] */
#define ES_ITEM_KEYS         0x0013AA08u  /* per-word XOR key, read from the module [JP: match from us200: unique] */
#define ES_PLAY_MODE_BYTE    0x00132A64u  /* JP: match from us200: unique */
#define ES_STYLE_BYTE        0x00132A65u  /* options struct 0x130E58 +5: 0 4T, 1 6T, 2 3.2T, 3 4.2T, 4 6.2T [JP: match from us200: unique] */
#define ES_SPEED_BYTE        0x00132A6Au  /* JP: match from us200: unique */
#define ES_APP_PTR           0x000CA72Cu  /* pointer to the scene machine [JP: match from us200: unique] */
#define ES_SCENE_WORD      0x0805E874u  /* a fallback only (the pointer at ES_APP_PTR is read first); KR value, not measured here */
#define ES_TITLE_CLASS       0x000CC774u  /* JP: match from us200: unique */
#define ES_TITLE_SUB_OPTION  5u           /* the title object's sub-state (+0x10) while the game's OPTION is open */
#define ES_AES_TD            0x000C6270u  /* the game's own AES tables [JP: match from us200: unique] */
#define ES_AES_S             0x000C5170u  /* JP: match from us200: unique */
#define ES_UMD_FMT_LO        0x000BB5E8u  /* JP: the anti-copy check's format strings: the KR block (0xB9A00..0xB9D00) found by its first string; same 0x300 span */
#define ES_UMD_FMT_HI        0x000BB8E8u  /* JP: end of the same span */

/* ---- code addresses (return addresses and call targets) ---- */
#define ES_CALL_DEQUE_ERASE  0x000B2688u  /* deque::erase(out, pos) [JP: match from us200: unique] */
#define ES_CALL_PACK_REMOVE  0x0006F148u  /* JP: match from us200: unique */
#define ES_RA_LEVEL_A        0x000280DCu  /* player level queried by the 4.2T gate [JP: match from us200: unique] */
#define ES_RA_LEVEL_B        0x0002DD94u  /* JP: match from us200: unique */
#define ES_RA_ITEM_MSG_A     0x00041AA0u  /* "you got an item" notices [JP: match from us200: unique] */
#define ES_RA_ITEM_MSG_B     0x00043940u  /* similar match [JP: match from us200: unique] */
#define ES_RA_ITEM_MSG_C     0x00043994u  /* similar match [JP: match from us200: unique] */
#define ES_RA_UNLOCK_MSG_A   0x00041AF8u  /* unlock notices [JP: match from us200: unique] */
#define ES_RA_UNLOCK_MSG_B   0x00041B2Cu  /* bracket match [JP: match from us200: unique] */
#define ES_RA_PATTERN_MSG_A  0x000437ECu  /* "new HD / SS pattern" [JP: match from us200: unique] */
#define ES_RA_PATTERN_MSG_B  0x00043810u  /* similar match [JP: match from us200: unique] */
#define ES_RA_MSG_PROBE      0x00043734u  /* similar match [JP: match from us200: unique] */
#define ES_RA_SONG_START_A   0x00020944u  /* 0x20578: judge initialisation [JP: match from us200: unique] */
#define ES_RA_SONG_START_B   0x00021480u  /* 0x210CC: judge restart (retry) [JP: match from us200: unique] */
#define ES_RA_FEVER_UP_A     0x00025A0Cu  /* Fever x4 / x5 speed the lane up [JP: match from us200: unique] */
#define ES_RA_FEVER_UP_B     0x00025A3Cu  /* similar match [JP: match from us200: unique] */
#define ES_RA_FEVER_DOWN_A   0x00024938u  /* the Fever's scroll back, six call sites [JP: match from us200: unique] */
#define ES_RA_FEVER_DOWN_B   0x0002494Cu  /* JP: match from us200: unique */
#define ES_RA_FEVER_DOWN_C   0x000255C0u  /* similar match [JP: match from us200: unique] */
#define ES_RA_FEVER_DOWN_D   0x000255E0u  /* similar match [JP: match from us200: unique] */
#define ES_RA_FEVER_DOWN_E   0x0002575Cu  /* similar match [JP: match from us200: unique] */
#define ES_RA_FEVER_DOWN_F   0x0002577Cu  /* similar match [JP: match from us200: unique] */
#define ES_RA_LIST_L         0x000313FCu  /* after the list's "L pressed?" test [JP: match from us200: similar, 0.987 call-context ok] */
#define ES_RA_LIST_R         0x000314B0u  /* after the "R pressed?" test [JP: match from us200: similar, 0.987 call-context ok] */
#define ES_RA_EFF_UP         0x000318FCu  /* JP: match from us200: unique */
#define ES_RA_EFF_DOWN       0x00031794u  /* JP: match from us200: unique */
#define ES_RA_SCORE_PANEL    0x00032004u  /* getScore called by the song select panel [JP: match from us200: similar, 1.0 call-context ok] */
#define ES_RA_SCORE_RESULT   0x00044798u  /* getScore called by the result screen [JP: match from us200: unique] */
#define ES_RA_NUMBER_RESULT  0x0004449Cu  /* setNumber of the result screen's score [JP: match from us200: unique] */

/* ---- struct offsets ---- */
#define ES_O_SCENE_JUDGE     0xCu  /* scene -> judge -- not in the 74-list; same struct as KR, checked at run time (docs/editions.md section 12) */
#define ES_O_CHART_BPM_BITS  0xCu  /* chart: the first tempo (float bits) -- not in the 74-list; same struct as KR, checked at run time (docs/editions.md section 12) */
#define ES_O_CHART_BPM_END   0x14u  /* readable up to here -- stable+conflict: 709 of 740 functions keep it, 8 aligned insns differ */
#define ES_O_JUDGE_BPM       0x20u  /* 1 aligned instruction differs in the match (stable+conflict); checked at run time (docs/editions.md section 12) */
#define ES_O_JUDGE_LANE      0x55Cu  /* judge -> lane */
#define ES_O_JUDGE_LANE_END  0x560u
#define ES_O_JUDGE_SCORE_CNT 0x810u  /* judge: note count (u16) */
#define ES_O_JUDGE_SCORE_SUM 0x814u  /* judge: weight sum (u32) */
#define ES_O_JUDGE_SCORE_END 0x818u
#define ES_O_LANE_LINE       0x12B0u  /* lane: judgement line -- the one conflict is KR 0x69D84/0x69D94, a routine that does not exist here; the 20 lane users all keep 0x12B0 */
#define ES_O_LANE_LINE_END   0x12B4u  /* same as ES_O_LANE_LINE */
#define ES_O_LANE_TARGET     0x1940u  /* lane: speed target */
#define ES_O_LANE_SPEED      0x1944u  /* lane: speed in use */
#define ES_O_LANE_END        0x1948u
#define ES_O_FEVER_AUTO      0x148u  /* judge's Fever: auto-fever flag */
#define ES_O_FEVER_END       0x14Cu  /* stable+conflict: 16 of 18 functions keep it, 3 aligned insns differ */

/* poke_resolve paths: "*addr+off*" reads a pointer */
#define ES_PATH_JUDGE        "*0xCA72C+0*+0xC*"
#define ES_PATH_FEVER        "*0xCA72C+0*+0xC*+0x564*"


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
