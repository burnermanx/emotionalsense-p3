/* us101: US update 1.01 (ULUS10538 disc 1.00, PBOOT.PBP, APP_VER 01.01). Same names as kr100.h; written by scripts/edition_study/s13_table.py
 * from us200.h through the signature match of s3_match.py with us200 as the reference, then reviewed by hand.
 * Facts about the code (addresses, offsets); nothing here is game content. Each line says how it was matched. */


#define ES_EDITION_KEY "us101"
#define ES_DISC_EDITION "us100"   /* the disc is the US100 disc's */

/* The glyph rules of the button styles (Xbox, Steam Deck, Switch): a list of psp_glyph_rule rows, included by game/hle_djmax.c */
#define ES_GLYPH_RULES_INC "editions/us100_glyphs.inc"


/* Which face button the game itself confirms with in its menus (KR 1.00: circle, 0; the US builds: cross, 1). The host's
 * confirm option is the player's wish; the circle/cross swap on the pad value is on when the two differ. */
#define ES_NATIVE_CONFIRM_CROSS 1   /* US code lineage; to be measured by the routes */

/* ---- wrapped guest functions ---- */
#define ES_FN_PACK_LOAD      0007E6B0  /* texture pack / resident package loader [US101: match from us200: unique] */
#define ES_FN_UMD_CHECK_LOG  00062220  /* the anti-copy check's log formatter [US101: match from us200: unique] */
#define ES_FN_PLAYER_LEVEL   000550E0  /* the unlock lock: the player level query [US101: match from us200: unique] */
#define ES_FN_SOUND_START_A  000780E0  /* the sound player starts: Respect sets the speed [US101: match from us200: unique] */
#define ES_FN_CHART_PARSED   00078C48
#define ES_FN_SCENE_REQUEST  0001648C
#define ES_SONG_LIST         0x00136210u
#define ES_FN_SOUND_START_B  00078148  /* US101: the jal target of 0x1FCA8, the counterpart of PSN 0x1F738 (jal 0x77C78); the match's order pick 0x78140 is the first of the three stubs (caller 0x171B4). Only traces */
#define ES_FN_MESSAGE        00001674  /* window message: the unlock notices [US101: match from us200: unique] */
#define ES_FN_PLAY_MARK      000557E4  /* "this chart has a play mark" [US101: match from us200: context, 1.0] */
#define ES_FN_LEVELUP_SHOW   00040DB0  /* (dialog, on): starts or ends the level up dialog of the result screen */
#define ES_FN_HAS_PATTERN    00056828  /* "the song has this pattern" [US101: match from us200: unique] */
#define ES_FN_AES_BLOCK      00082290  /* the AES block decrypt (native replacement) [US101: match from us200: unique] */
#define ES_FN_JUDGE_INIT     0001B560  /* judge initialisation: Respect forgets the Fever steps [US101: match from us200: similar, 1.0] */
#define ES_FN_LANE_UP        00017FE4  /* lane speed one step up [US101: match from us200: unique] */
#define ES_FN_LANE_DOWN      00018058  /* lane speed one step down [US101: match from us200: unique] */
#define ES_FN_LIST_DRAW      0002D6A4  /* the song list's draw (speed overlay) [US101: match from us200: unique] */
#define ES_FN_LIST_BADGE     0002D99C  /* the list's badge [US101: match from us200: unique] */
#define ES_FN_LIST_INPUT     0006E1E4  /* the list's input [US101: match from us200: unique] */
#define ES_FN_EFFECT_STEP    0005A80C  /* effector menu: index of the new speed [US101: match from us200: unique] */
#define ES_FN_GET_SCORE      00055BB4  /* getScore(db, style, song, difficulty) [US101: match from us200: context, 1.0] */
#define ES_FN_SET_NUMBER     00042514  /* setNumber(obj, value, digits, slot, ...) [US101: match from us200: unique] */
#define ES_FN_SCORE_DRAW     00020CC4   /* draw of the score player's notes and bar lines [match from kr100: unique] */
#define ES_FN_LANE_RECT      0006EC84   /* draws one textured rectangle(texture, {x0,y0,x1,y1}, uv, colour) */
#define ES_FN_LANE_NOTE      000199F8   /* draws one short note(lane, track, f64 ticks from now) */
#define ES_FN_GU_GETMEM      0009CA5C   /* sceGuGetMemory */

/* ---- the score player (the judge object): audio/video offsets ---- */
#define ES_RA_SOUND_RESUME   0x00078160u  /* return address of the resume's call to SOUND_START_A [match from kr100: unique, call context ok] */
#define ES_SCORE_OFF_ACCUM   16u          /* double: clock ms not yet turned into ticks */
#define ES_SCORE_OFF_TICK_MS 24u          /* double: ms of one tick */
#define ES_SCORE_OFF_ELAPSED 40u          /* double: tick with its fraction, where the notes are drawn */
#define ES_SCORE_OFF_TICK    48u          /* u32: current tick */
#define ES_LANE_OFF_ELAPSED  0x1920u      /* lane: its copy of the elapsed ticks (bar lines) */
/* the lane's calls to ES_FN_LANE_RECT (exact notes, lane.c): return addresses */
#define ES_RA_LANE_SPRITE    0x00018864u  /* in the sprite draw, called ... */
#define ES_RA_LANE_NOTE      0x00019C38u  /* ... by the note draw */
#define ES_RA_LANE_BAR       0x000187E4u  /* a bar line */
#define ES_RA_LANE_BARS      0x00018FECu  /* the first call of each round of the bar line loop */
#define ES_RA_LANE_HOLD      0x0001A000u  /* a long note: its far end; the body, the near end and the side track piece are 0xAC, 0x160 and 0x1F4 after */

/* ---- globals (.data/.bss) ---- */
#define ES_SONG_TABLE        0x00132550u  /* 100 songs x 5 styles x 3 levels x 10 bytes [US101: match from us200: unique] */
#define ES_MODE_TABLE        0x00135FE8u  /* [5 modes][3 stages] {song id, difficulty} [US101: match from us200: unique(shift), shift +0x2c0, 78/78 nearby refs] */
#define ES_ITEM_BITS         0x0013602Cu  /* 271 ownership bits, 9 words [US101: match from us200: unique] */
#define ES_ITEM_KEYS         0x0013A488u  /* per-word XOR key, read from the module [US101: match from us200: unique] */
#define ES_PLAY_MODE_BYTE    0x001324E4u  /* US101: match from us200: unique */
#define ES_STYLE_BYTE        0x001324E5u  /* options struct 0x130E58 +5: 0 4T, 1 6T, 2 3.2T, 3 4.2T, 4 6.2T [US101: match from us200: unique] */
#define ES_SPEED_BYTE        0x001324EAu  /* US101: match from us200: unique */
#define ES_APP_PTR           0x000CA1B0u  /* pointer to the scene machine [US101: match from us200: unique] */
#define ES_SCENE_WORD      0x0805E874u  /* a fallback only (the pointer at ES_APP_PTR is read first); KR value, not measured here */
#define ES_TITLE_CLASS       0x000CC1FCu  /* US101: match from us200: unique */
#define ES_TITLE_SUB_OPTION  5u           /* the title object's sub-state (+0x10) while the game's OPTION is open */
#define ES_AES_TD            0x000C5CF8u  /* the game's own AES tables [US101: match from us200: unique] */
#define ES_AES_S             0x000C4BF8u  /* US101: match from us200: unique */
#define ES_UMD_FMT_LO        0x00000000u  /* the anti-copy check's format strings -- no anti-copy check in the PSN executable: the trace filter stays off */
#define ES_UMD_FMT_HI        0x00000000u  /* no anti-copy check in the PSN executable: the trace filter stays off */

/* ---- code addresses (return addresses and call targets) ---- */
#define ES_CALL_DEQUE_ERASE  0x000B143Cu  /* deque::erase(out, pos) [US101: match from us200: similar, 0.936] */
#define ES_CALL_PACK_REMOVE  0x0006F1A4u  /* US101: match from us200: unique */
#define ES_RA_LEVEL_A        0x00027E7Cu  /* player level queried by the 4.2T gate [US101: match from us200: unique] */
#define ES_RA_LEVEL_B        0x0002DB34u  /* US101: match from us200: unique */
#define ES_RA_ITEM_MSG_A     0x00041848u  /* "you got an item" notices [US101: match from us200: unique] */
#define ES_RA_ITEM_MSG_B     0x000436E8u  /* US101: match from us200: unique */
#define ES_RA_ITEM_MSG_C     0x0004373Cu  /* US101: match from us200: unique */
#define ES_RA_UNLOCK_MSG_A   0x000418A0u  /* unlock notices [US101: match from us200: unique] */
#define ES_RA_UNLOCK_MSG_B   0x000418D4u  /* US101: match from us200: unique */
#define ES_RA_PATTERN_MSG_A  0x00043594u  /* "new HD / SS pattern" [US101: match from us200: unique] */
#define ES_RA_PATTERN_MSG_B  0x000435B8u  /* US101: match from us200: unique */
#define ES_RA_MSG_PROBE      0x000434DCu  /* US101: match from us200: unique */
#define ES_RA_SONG_START_A   0x00020714u  /* 0x20578: judge initialisation [US101: match from us200: unique] */
#define ES_RA_SONG_START_B   0x00021250u  /* 0x210CC: judge restart (retry) [US101: match from us200: unique] */
#define ES_RA_FEVER_UP_A     0x000257ACu  /* Fever x4 / x5 speed the lane up [US101: match from us200: unique] */
#define ES_RA_FEVER_UP_B     0x000257DCu  /* US101: match from us200: unique */
#define ES_RA_FEVER_DOWN_A   0x000246FCu  /* the Fever's scroll back, six call sites [US101: match from us200: unique] */
#define ES_RA_FEVER_DOWN_B   0x00024710u  /* US101: match from us200: unique */
#define ES_RA_FEVER_DOWN_C   0x00025360u  /* US101: match from us200: unique */
#define ES_RA_FEVER_DOWN_D   0x00025380u  /* US101: match from us200: unique */
#define ES_RA_FEVER_DOWN_E   0x000254FCu  /* US101: match from us200: unique */
#define ES_RA_FEVER_DOWN_F   0x0002551Cu  /* US101: match from us200: unique */
#define ES_RA_LIST_L         0x0003119Cu  /* after the list's "L pressed?" test [US101: match from us200: similar, 0.987 call-context ok] */
#define ES_RA_LIST_R         0x00031250u  /* after the "R pressed?" test [US101: match from us200: similar, 0.987 call-context ok] */
#define ES_RA_EFF_UP         0x0003169Cu  /* US101: match from us200: unique */
#define ES_RA_EFF_DOWN       0x00031534u  /* US101: match from us200: unique */
#define ES_RA_SCORE_PANEL    0x00031DA4u  /* getScore called by the song select panel [US101: match from us200: similar, 1.0 call-context ok] */
#define ES_RA_SCORE_RESULT   0x00044540u  /* getScore called by the result screen [US101: match from us200: unique] */
#define ES_RA_NUMBER_RESULT  0x00044244u  /* setNumber of the result screen's score [US101: match from us200: unique] */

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
#define ES_PATH_JUDGE        "*0xCA1B0+0*+0xC*"
#define ES_PATH_FEVER        "*0xCA1B0+0*+0xC*+0x564*"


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
