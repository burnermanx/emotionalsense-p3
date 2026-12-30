/* us100: US disc 1.00 (ULUS10538, DISC_VERSION 1.01, APP_VER 01.00). Same names as kr100.h; generated from it by scripts/edition_study/s12_table.py and reviewed by hand.
 * Facts about the code (addresses, offsets); nothing here is game content. Where a line has a note, the value is not a unique
 * identical-bytes match; the note says how it was confirmed (disassembly, call context or a run). */

#define ES_EDITION_KEY "us100"

/* The glyph rules of the button styles (Xbox, Steam Deck, Switch): a list of psp_glyph_rule rows, included by game/hle_djmax.c */
#define ES_GLYPH_RULES_INC "editions/us100_glyphs.inc"


/* Which face button the game itself confirms with in its menus (KR 1.00: circle, 0; the US builds: cross, 1). The host's
 * confirm option is the player's wish; the circle/cross swap on the pad value is on when the two differ. */
#define ES_NATIVE_CONFIRM_CROSS 1   /* measured: the menus confirm with cross (a circle press from the KR routes only works with the swap on) */

/* ---- wrapped guest functions ---- */
#define ES_FN_PACK_LOAD      0007F330  /* texture pack / resident package loader -- us100: matched by the callees only; same shape as KR (loads at +0x48/+0, deque erase, pack remove), 95 instructions */
#define ES_FN_UMD_CHECK_LOG  000611D4  /* the anti-copy check's log formatter */
#define ES_FN_PLAYER_LEVEL   000547B0  /* the unlock lock: the player level query */
#define ES_FN_SOUND_START_A  00077088  /* the sound player starts: Respect sets the speed */
#define ES_FN_CHART_PARSED   00077BF0
#define ES_FN_SCENE_REQUEST  00016388
#define ES_SONG_LIST         0x00134A48u
#define ES_FN_SOUND_START_B  000770F0  /* KR 0x7718C is the 2-instruction stub right before the thunk that calls the sound start (KR 0x77194 jal 0x77124); same position here (thunk 0x770F8 calls 0x77088). The match picked 0x770E8, the stub before it (KR's other stub, called from KR 0x170A4 = US 0x17094). Call sites: KR 0x1FB14 = US 0x1FB48. Only traces, no behaviour */
#define ES_FN_MESSAGE        0000163C  /* window message: the unlock notices */
#define ES_FN_PLAY_MARK      00054EB4  /* "this chart has a play mark" -- several identical routines, told apart by their callees */
#define ES_FN_LEVELUP_SHOW   00040950  /* (dialog, on): starts or ends the level up dialog of the result screen */
#define ES_FN_HAS_PATTERN    00055EB4  /* "the song has this pattern" */
#define ES_FN_AES_BLOCK      00081168  /* the AES block decrypt (native replacement) */
#define ES_FN_JUDGE_INIT     0001B440  /* judge initialisation: Respect forgets the Fever steps -- only relocated immediates differ from KR (checked by disassembly) */
#define ES_FN_LANE_UP        00017EC4  /* lane speed one step up */
#define ES_FN_LANE_DOWN      00017F38  /* lane speed one step down */
#define ES_FN_LIST_DRAW      0002D35C  /* the song list's draw (speed overlay) */
#define ES_FN_LIST_BADGE     0002D654  /* the list's badge */
#define ES_FN_LIST_INPUT     0006D198  /* the list's input */
#define ES_FN_EFFECT_STEP    00059A84  /* effector menu: index of the new speed */
#define ES_FN_GET_SCORE      00055284  /* getScore(db, style, song, difficulty) -- several identical routines, told apart by their callees */
#define ES_FN_SET_NUMBER     000420A0  /* setNumber(obj, value, digits, slot, ...) */
#define ES_FN_SCORE_DRAW     00020B78   /* draw of the score player's notes and bar lines [match from kr100: unique] */
#define ES_FN_LANE_RECT      0006DC38   /* draws one textured rectangle(texture, {x0,y0,x1,y1}, uv, colour) */
#define ES_FN_LANE_NOTE      000198D8   /* draws one short note(lane, track, f64 ticks from now) */
#define ES_FN_GU_GETMEM      0009B914   /* sceGuGetMemory */

/* ---- the score player (the judge object): audio/video offsets ---- */
#define ES_RA_SOUND_RESUME   0x00077108u  /* return address of the resume's call to SOUND_START_A [match from kr100: unique, call context ok] */
#define ES_SCORE_OFF_ACCUM   16u          /* double: clock ms not yet turned into ticks */
#define ES_SCORE_OFF_TICK_MS 24u          /* double: ms of one tick */
#define ES_SCORE_OFF_ELAPSED 40u          /* double: tick with its fraction, where the notes are drawn */
#define ES_SCORE_OFF_TICK    48u          /* u32: current tick */
#define ES_LANE_OFF_ELAPSED  0x1920u      /* lane: its copy of the elapsed ticks (bar lines) */
/* the lane's calls to ES_FN_LANE_RECT (exact notes, lane.c): return addresses */
#define ES_RA_LANE_SPRITE    0x00018744u  /* in the sprite draw, called ... */
#define ES_RA_LANE_NOTE      0x00019B18u  /* ... by the note draw */
#define ES_RA_LANE_BAR       0x000186C4u  /* a bar line */
#define ES_RA_LANE_BARS      0x00018ECCu  /* the first call of each round of the bar line loop */
#define ES_RA_LANE_HOLD      0x00019EE0u  /* a long note: its far end; the body, the near end and the side track piece are 0xAC, 0x160 and 0x1F4 after */

/* ---- globals (.data/.bss) ---- */
#define ES_SONG_TABLE        0x00130D88u  /* 100 songs x 5 styles x 3 levels x 10 bytes */
#define ES_MODE_TABLE        0x00134820u  /* [5 modes][3 stages] {song id, difficulty} */
#define ES_ITEM_BITS         0x00134864u  /* 271 ownership bits, 9 words */
#define ES_ITEM_KEYS         0x00138CC0u  /* per-word XOR key, read from the module */
#define ES_PLAY_MODE_BYTE    0x00130D1Cu
#define ES_STYLE_BYTE        0x00130D1Du  /* options struct 0x130E58 +5: 0 4T, 1 6T, 2 3.2T, 3 4.2T, 4 6.2T */
#define ES_SPEED_BYTE        0x00130D22u
#define ES_APP_PTR           0x000C89F0u  /* pointer to the scene machine */
#define ES_SCENE_WORD      0x0805E874u  /* a fallback only (the pointer at ES_APP_PTR is read first); KR value, not measured here */
#define ES_TITLE_CLASS       0x000CAA3Cu
#define ES_TITLE_SUB_OPTION  5u           /* the title object's sub-state (+0x10) while the game's OPTION is open */
#define ES_AES_TD            0x000C4538u  /* the game's own AES tables */
#define ES_AES_S             0x000C3438u
#define ES_UMD_FMT_LO        0x000B98F8u  /* the anti-copy check's format strings */
#define ES_UMD_FMT_HI        0x000B9BF8u

/* ---- code addresses (return addresses and call targets) ---- */
#define ES_CALL_DEQUE_ERASE  0x000B10BCu  /* deque::erase(out, pos) -- no identical bytes; it is the callee of the pack loader's erase call (PSN 0x7E294), same position as KR 0x7F51C */
#define ES_CALL_PACK_REMOVE  0x0006E158u
#define ES_RA_LEVEL_A        0x00027CF8u  /* player level queried by the 4.2T gate */
#define ES_RA_LEVEL_B        0x0002D7ECu
#define ES_RA_ITEM_MSG_A     0x000413E4u  /* "you got an item" notices */
#define ES_RA_ITEM_MSG_B     0x00043258u
#define ES_RA_ITEM_MSG_C     0x000432A8u  /* KR's own value (jal at +0x43260 returns at 0x43268); the equivalent address keeps KR's +4 */
#define ES_RA_UNLOCK_MSG_A   0x00041438u  /* unlock notices */
#define ES_RA_UNLOCK_MSG_B   0x00041468u
#define ES_RA_PATTERN_MSG_A  0x00043118u  /* "new HD / SS pattern" */
#define ES_RA_PATTERN_MSG_B  0x00043138u
#define ES_RA_MSG_PROBE      0x00043064u
#define ES_RA_SONG_START_A   0x000205B4u  /* 0x20578: judge initialisation */
#define ES_RA_SONG_START_B   0x00021108u  /* 0x210CC: judge restart (retry) */
#define ES_RA_FEVER_UP_A     0x000255FCu  /* Fever x4 / x5 speed the lane up */
#define ES_RA_FEVER_UP_B     0x0002562Cu
#define ES_RA_FEVER_DOWN_A   0x000245A8u  /* the Fever's scroll back, six call sites */
#define ES_RA_FEVER_DOWN_B   0x000245BCu
#define ES_RA_FEVER_DOWN_C   0x000251C0u
#define ES_RA_FEVER_DOWN_D   0x000251E0u
#define ES_RA_FEVER_DOWN_E   0x00025358u
#define ES_RA_FEVER_DOWN_F   0x00025378u
#define ES_RA_LIST_L         0x00030E2Cu  /* after the list's "L pressed?" test -- similar match; confirmed by the call context: the jal two words before calls ES_FN_LIST_INPUT here too, same order as KR */
#define ES_RA_LIST_R         0x00030EE0u  /* after the "R pressed?" test -- similar match; confirmed by the call context: the jal two words before calls ES_FN_LIST_INPUT here too, same order as KR */
#define ES_RA_EFF_UP         0x0003132Cu
#define ES_RA_EFF_DOWN       0x000311C4u
#define ES_RA_SCORE_PANEL    0x00031A34u  /* getScore called by the song select panel -- similar match; confirmed by the call context: the jal two words before calls ES_FN_GET_SCORE here too, same order as KR */
#define ES_RA_SCORE_RESULT   0x00043FB4u  /* getScore called by the result screen */
#define ES_RA_NUMBER_RESULT  0x00043CB8u  /* setNumber of the result screen's score */

/* ---- struct offsets ---- */
#define ES_O_SCENE_JUDGE     0xCu  /* scene -> judge -- not in the 74-list; same struct as KR, checked at run time (docs/editions.md section 12) */
#define ES_O_CHART_BPM_BITS  0xCu  /* chart: the first tempo (float bits) -- not in the 74-list; same struct as KR, checked at run time (docs/editions.md section 12) */
#define ES_O_CHART_BPM_END   0x14u  /* readable up to here */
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
#define ES_O_FEVER_END       0x14Cu

/* poke_resolve paths: "*addr+off*" reads a pointer */
#define ES_PATH_JUDGE        "*0xC89F0+0*+0xC*"
#define ES_PATH_FEVER        "*0xC89F0+0*+0xC*+0x564*"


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
