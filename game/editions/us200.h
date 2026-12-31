/* us200: US PSN 2.00 (ULUS10538, DISC_VERSION 2.00, APP_VER 02.00). Same names as kr100.h; generated from it by scripts/edition_study/s12_table.py and reviewed by hand.
 * Facts about the code (addresses, offsets); nothing here is game content. Where a line has a note, the value is not a unique
 * identical-bytes match; the note says how it was confirmed (disassembly, call context or a run). */

#define ES_EDITION_KEY "us200"

/* The glyph rules of the button styles (Xbox, Steam Deck, Switch): a list of psp_glyph_rule rows, included by game/hle_djmax.c */
#define ES_GLYPH_RULES_INC "editions/us200_glyphs.inc"


/* Which face button the game itself confirms with in its menus (KR 1.00: circle, 0; the US builds: cross, 1). The host's
 * confirm option is the player's wish; the circle/cross swap on the pad value is on when the two differ. */
#define ES_NATIVE_CONFIRM_CROSS 1   /* measured: the menus confirm with cross (a circle press from the KR routes only works with the swap on) */

/* ---- wrapped guest functions ---- */
#define ES_FN_PACK_LOAD      0007E1A8  /* texture pack / resident package loader -- no signature match (0.099); found by its callers: it is the routine that loops the deque at +0x48 and ends with jal pack-remove (0x6EC70) then deque::erase (0xB131C), 95 instructions like the US disc's, same loads and loop */
#define ES_FN_UMD_CHECK_LOG  00061CEC  /* the anti-copy check's log formatter */
#define ES_FN_PLAYER_LEVEL   00054B88  /* the unlock lock: the player level query */
#define ES_FN_SOUND_START_A  00077C10  /* the sound player starts: Respect sets the speed */
#define ES_FN_CHART_PARSED   00078778
#define ES_FN_SCENE_REQUEST  00015DF8
#define ES_SONG_LIST         0x00135F50u
#define ES_FN_SOUND_START_B  00077C78  /* the stub called from PSN 0x1F738, the counterpart of KR 0x1FB14 (jal 0x7718C); the match's 0x77C70 is the other stub (PSN 0x16B20 = KR 0x170A4). Only traces */
#define ES_FN_MESSAGE        00001680  /* window message: the unlock notices -- no match (0.439): the PSN function takes one more argument (t1 & 0xFF, new sixth parameter); same body, same a0/a1/a2/a3/t0, and its 13 call sites follow the KR ones in order (KR 0x413A0.. = PSN 0x412A8..) */
#define ES_FN_PLAY_MARK      0005528C  /* "this chart has a play mark" -- several identical routines, told apart by their callees */
#define ES_FN_LEVELUP_SHOW   00040818  /* (dialog, on): starts or ends the level up dialog of the result screen */
#define ES_FN_HAS_PATTERN    000562D0  /* "the song has this pattern" */
#define ES_FN_AES_BLOCK      00081DAC  /* the AES block decrypt (native replacement) */
#define ES_FN_JUDGE_INIT     0001AEF0  /* judge initialisation: Respect forgets the Fever steps -- only relocated immediates differ from KR (checked by disassembly) */
#define ES_FN_LANE_UP        00017950  /* lane speed one step up */
#define ES_FN_LANE_DOWN      000179C4  /* lane speed one step down */
#define ES_FN_LIST_DRAW      0002D0EC  /* the song list's draw (speed overlay) */
#define ES_FN_LIST_BADGE     0002D3E4  /* the list's badge */
#define ES_FN_LIST_INPUT     0006DCB0  /* the list's input */
#define ES_FN_EFFECT_STEP    0005A2C8  /* effector menu: index of the new speed */
#define ES_FN_GET_SCORE      0005565C  /* getScore(db, style, song, difficulty) -- several identical routines, told apart by their callees */
#define ES_FN_SET_NUMBER     00041F7C  /* setNumber(obj, value, digits, slot, ...) */
#define ES_FN_SCORE_DRAW     00020754   /* draw of the score player's notes and bar lines [match from kr100: unique] */
#define ES_FN_LANE_RECT      0006E750   /* draws one textured rectangle(texture, {x0,y0,x1,y1}, uv, colour) */
#define ES_FN_LANE_NOTE      00019388   /* draws one short note(lane, track, f64 ticks from now) */
#define ES_FN_GU_GETMEM      0009C55C   /* sceGuGetMemory */

/* ---- the score player (the judge object): audio/video offsets ---- */
#define ES_RA_SOUND_RESUME   0x00077C90u  /* return address of the resume's call to SOUND_START_A [match from kr100: unique, call context ok] */
#define ES_SCORE_OFF_ACCUM   16u          /* double: clock ms not yet turned into ticks */
#define ES_SCORE_OFF_TICK_MS 24u          /* double: ms of one tick */
#define ES_SCORE_OFF_ELAPSED 40u          /* double: tick with its fraction, where the notes are drawn */
#define ES_SCORE_OFF_TICK    48u          /* u32: current tick */
#define ES_LANE_OFF_ELAPSED  0x1920u      /* lane: its copy of the elapsed ticks (bar lines) */
/* the lane's calls to ES_FN_LANE_RECT (exact notes, lane.c): return addresses */
#define ES_RA_LANE_SPRITE    0x000181F4u  /* in the sprite draw, called ... */
#define ES_RA_LANE_NOTE      0x000195C8u  /* ... by the note draw */
#define ES_RA_LANE_BAR       0x00018174u  /* a bar line */
#define ES_RA_LANE_BARS      0x0001897Cu  /* the first call of each round of the bar line loop */
#define ES_RA_LANE_HOLD      0x00019990u  /* a long note: its far end; the body, the near end and the side track piece are 0xAC, 0x160 and 0x1F4 after */

/* ---- globals (.data/.bss) ---- */
#define ES_SONG_TABLE        0x00132290u  /* 100 songs x 5 styles x 3 levels x 10 bytes */
#define ES_MODE_TABLE        0x00135D28u  /* [5 modes][3 stages] {song id, difficulty} */
#define ES_ITEM_BITS         0x00135D6Cu  /* 271 ownership bits, 9 words */
#define ES_ITEM_KEYS         0x0013A1C8u  /* per-word XOR key, read from the module */
#define ES_PLAY_MODE_BYTE    0x00132224u
#define ES_STYLE_BYTE        0x00132225u  /* options struct 0x130E58 +5: 0 4T, 1 6T, 2 3.2T, 3 4.2T, 4 6.2T */
#define ES_SPEED_BYTE        0x0013222Au
#define ES_APP_PTR           0x000C9F2Cu  /* pointer to the scene machine */
#define ES_SCENE_WORD      0x0805E874u  /* a fallback only (the pointer at ES_APP_PTR is read first); KR value, not measured here */
#define ES_TITLE_CLASS       0x000CBF74u
#define ES_TITLE_SUB_OPTION  5u           /* the title object's sub-state (+0x10) while the game's OPTION is open */
#define ES_AES_TD            0x000C5A68u  /* the game's own AES tables */
#define ES_AES_S             0x000C4968u
#define ES_UMD_FMT_LO        0x00000000u  /* the anti-copy check's format strings -- no anti-copy check in the PSN executable: the trace filter stays off */
#define ES_UMD_FMT_HI        0x00000000u  /* no anti-copy check in the PSN executable: the trace filter stays off */

/* ---- code addresses (return addresses and call targets) ---- */
#define ES_CALL_DEQUE_ERASE  0x000B131Cu  /* deque::erase(out, pos) -- no identical bytes; it is the callee of the pack loader's erase call (PSN 0x7E294), same position as KR 0x7F51C */
#define ES_CALL_PACK_REMOVE  0x0006EC70u
#define ES_RA_LEVEL_A        0x0002793Cu  /* player level queried by the 4.2T gate */
#define ES_RA_LEVEL_B        0x0002D57Cu
#define ES_RA_ITEM_MSG_A     0x000412B0u  /* "you got an item" notices -- bracket match; confirmed by the call context: the jal two words before calls ES_FN_MESSAGE here too, same order as KR */
#define ES_RA_ITEM_MSG_B     0x00043150u  /* similar match; confirmed by the call context: the jal two words before calls ES_FN_MESSAGE here too, same order as KR */
#define ES_RA_ITEM_MSG_C     0x000431A4u  /* similar match; confirmed by the call context: the jal two words before calls ES_FN_MESSAGE here too, same order as KR; KR's own value (jal at +0x43260 returns at 0x43268); the equivalent address keeps KR's +4 */
#define ES_RA_UNLOCK_MSG_A   0x00041308u  /* unlock notices -- bracket match; confirmed by the call context: the jal two words before calls ES_FN_MESSAGE here too, same order as KR */
#define ES_RA_UNLOCK_MSG_B   0x0004133Cu  /* bracket match; confirmed by the call context: the jal two words before calls ES_FN_MESSAGE here too, same order as KR */
#define ES_RA_PATTERN_MSG_A  0x00042FFCu  /* "new HD / SS pattern" -- similar match; confirmed by the call context: the jal two words before calls ES_FN_MESSAGE here too, same order as KR */
#define ES_RA_PATTERN_MSG_B  0x00043020u  /* similar match; confirmed by the call context: the jal two words before calls ES_FN_MESSAGE here too, same order as KR */
#define ES_RA_MSG_PROBE      0x00042F44u  /* similar match; confirmed by the call context: the jal two words before calls ES_FN_MESSAGE here too, same order as KR */
#define ES_RA_SONG_START_A   0x000201A4u  /* 0x20578: judge initialisation */
#define ES_RA_SONG_START_B   0x00020CE0u  /* 0x210CC: judge restart (retry) -- similar match; confirmed by the call context: the jal two words before calls ES_FN_JUDGE_INIT here too, same order as KR */
#define ES_RA_FEVER_UP_A     0x0002526Cu  /* Fever x4 / x5 speed the lane up -- similar match; confirmed by the call context: the jal two words before calls ES_FN_LANE_UP here too, same order as KR */
#define ES_RA_FEVER_UP_B     0x0002529Cu  /* similar match; confirmed by the call context: the jal two words before calls ES_FN_LANE_UP here too, same order as KR */
#define ES_RA_FEVER_DOWN_A   0x00024198u  /* the Fever's scroll back, six call sites */
#define ES_RA_FEVER_DOWN_B   0x000241ACu
#define ES_RA_FEVER_DOWN_C   0x00024E20u  /* similar match; confirmed by the call context: the jal two words before calls ES_FN_LANE_DOWN here too, same order as KR */
#define ES_RA_FEVER_DOWN_D   0x00024E40u  /* similar match; confirmed by the call context: the jal two words before calls ES_FN_LANE_DOWN here too, same order as KR */
#define ES_RA_FEVER_DOWN_E   0x00024FBCu  /* similar match; confirmed by the call context: the jal two words before calls ES_FN_LANE_DOWN here too, same order as KR */
#define ES_RA_FEVER_DOWN_F   0x00024FDCu  /* similar match; confirmed by the call context: the jal two words before calls ES_FN_LANE_DOWN here too, same order as KR */
#define ES_RA_LIST_L         0x00030BE4u  /* after the list's "L pressed?" test -- similar match; confirmed by the call context: the jal two words before calls ES_FN_LIST_INPUT here too, same order as KR */
#define ES_RA_LIST_R         0x00030C98u  /* after the "R pressed?" test -- similar match; confirmed by the call context: the jal two words before calls ES_FN_LIST_INPUT here too, same order as KR */
#define ES_RA_EFF_UP         0x000310F0u
#define ES_RA_EFF_DOWN       0x00030F88u
#define ES_RA_SCORE_PANEL    0x000317F8u  /* getScore called by the song select panel -- similar match; confirmed by the call context: the jal two words before calls ES_FN_GET_SCORE here too, same order as KR */
#define ES_RA_SCORE_RESULT   0x00043FA8u  /* getScore called by the result screen */
#define ES_RA_NUMBER_RESULT  0x00043CACu  /* setNumber of the result screen's score */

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
#define ES_PATH_JUDGE        "*0xC9F2C+0*+0xC*"
#define ES_PATH_FEVER        "*0xC9F2C+0*+0xC*+0x564*"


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
