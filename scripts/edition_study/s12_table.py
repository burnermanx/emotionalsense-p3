#!/usr/bin/env python3
"""Round 48: write game/editions/us100.h and us200.h from the KR table (game/editions/kr100.h) and the signature match of
round 46 (~/es-v0/match.json, s3_match.py). Every line keeps the KR name and comment; the value is the match's target.
OVERRIDES holds what a person confirmed by disassembly (llvm-objdump --triple=mipsel on the relocated ELFs) where the
match was wrong or missing; each carries the reason. Nothing here is game content: addresses only.

    python3 scripts/edition_study/s12_table.py            # writes both
"""
import json, os, re, sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MATCH = json.load(open(Path(os.environ.get("ES_V0", Path.home() / "es-v0")) / "match.json"))
KR = (REPO / "game/editions/kr100.h").read_text()

# edition key -> (study name in match.json, SFO/APP_VER line, how the code addresses were confirmed)
EDITIONS = {
    "us100": ("us101d", "US disc 1.00 (ULUS10538, DISC_VERSION 1.01, APP_VER 01.00)"),
    "us200": ("us200", "US PSN 2.00 (ULUS10538, DISC_VERSION 2.00, APP_VER 02.00)"),
}

# name -> (value, why). Values are bare hex.
OVERRIDES = {
    "us100": {
        "ES_FN_SOUND_START_B": (0x770F0, "KR 0x7718C is the 2-instruction stub right before the thunk that calls the sound start (KR 0x77194 jal 0x77124); "
                                         "same position here (thunk 0x770F8 calls 0x77088). The match picked 0x770E8, the stub before it (KR's other stub, "
                                         "called from KR 0x170A4 = US 0x17094). Call sites: KR 0x1FB14 = US 0x1FB48. Only traces, no behaviour"),
    },
    "us200": {
        "ES_FN_PACK_LOAD": (0x7E1A8, "no signature match (0.099); found by its callers: it is the routine that loops the deque at +0x48 and ends with "
                                      "jal pack-remove (0x6EC70) then deque::erase (0xB131C), 95 instructions like the US disc's, same loads and loop"),
        "ES_FN_MESSAGE": (0x1680, "no match (0.439): the PSN function takes one more argument (t1 & 0xFF, new sixth parameter); same body, same "
                                  "a0/a1/a2/a3/t0, and its 13 call sites follow the KR ones in order (KR 0x413A0.. = PSN 0x412A8..)"),
        "ES_FN_SOUND_START_B": (0x77C78, "the stub called from PSN 0x1F738, the counterpart of KR 0x1FB14 (jal 0x7718C); the match's 0x77C70 is the other stub (PSN 0x16B20 = KR 0x170A4). Only traces"),
        "ES_UMD_FMT_LO": (0, "no anti-copy check in the PSN executable: the trace filter stays off"),
        "ES_UMD_FMT_HI": (0, "no anti-copy check in the PSN executable: the trace filter stays off"),
    },
}

NOTES = {
    "ES_FN_PACK_LOAD": "us100: matched by the callees only; same shape as KR (loads at +0x48/+0, deque erase, pack remove), 95 instructions",
    "ES_FN_PLAY_MARK": "several identical routines, told apart by their callees",
    "ES_FN_GET_SCORE": "several identical routines, told apart by their callees",
    "ES_CALL_DEQUE_ERASE": "no identical bytes; it is the callee of the pack loader's erase call (PSN 0x7E294), same position as KR 0x7F51C",
    "ES_FN_JUDGE_INIT": "only relocated immediates differ from KR (checked by disassembly)",
    "ES_O_SCENE_JUDGE": "not in the 74-list; same struct as KR, checked at run time (docs/editions.md section 12)",
    "ES_O_CHART_BPM_BITS": "not in the 74-list; same struct as KR, checked at run time (docs/editions.md section 12)",
    "ES_O_JUDGE_BPM": "1 aligned instruction differs in the match (stable+conflict); checked at run time (docs/editions.md section 12)",
    "ES_O_LANE_LINE": "the one conflict is KR 0x69D84/0x69D94, a routine that does not exist here; the 20 lane users all keep 0x12B0",
    "ES_O_LANE_LINE_END": "same as ES_O_LANE_LINE",
    "ES_RA_ITEM_MSG_C": "KR's own value (jal at +0x43260 returns at 0x43268); the equivalent address keeps KR's +4",
}


# Which wrapped function each return address calls (the jal two words before it); checked on both editions with the
# disassembly: the instruction at target-8 is a jal to the edition's counterpart of this function.
RA_CALLS = {"LEVEL": "PLAYER_LEVEL", "ITEM_MSG": "MESSAGE", "UNLOCK_MSG": "MESSAGE", "PATTERN_MSG": "MESSAGE", "MSG_PROBE": "MESSAGE",
            "SONG_START": "JUDGE_INIT", "FEVER_UP": "LANE_UP", "FEVER_DOWN": "LANE_DOWN", "LIST": "LIST_INPUT", "EFF": "EFFECT_STEP",
            "SCORE": "GET_SCORE", "NUMBER": "SET_NUMBER"}


def ra_callee(name):
    for k, v in RA_CALLS.items():
        if name.startswith("ES_RA_" + k):
            return "ES_FN_" + v


def build(key):
    study, title = EDITIONS[key]
    rows = {r["addr"]: r for r in MATCH["editions"][study]["rows"]}
    ov = OVERRIDES.get(key, {})
    out = [f"/* {key}: {title}. Same names as kr100.h; generated from it by scripts/edition_study/s12_table.py and reviewed by hand.",
           " * Facts about the code (addresses, offsets); nothing here is game content. Where a line has a note, the value is not a unique",
           " * identical-bytes match; the note says how it was confirmed (disassembly, call context or a run). */", "",
           f'#define ES_EDITION_KEY "{key}"', ""]
    mapped = {}
    for line in KR.split("\n")[8:]:
        if line.startswith("#define ES_NATIVE_CONFIRM_CROSS"):
            out.append("#define ES_NATIVE_CONFIRM_CROSS 1   /* measured: the menus confirm with cross (a circle press from the KR routes only works with the swap on) */")
            continue
        m = re.match(r"(#define (ES_\w+)\s+)(\S+)(\s*)(.*)$", line)
        if not m or m.group(2) == "ES_EDITION_KEY":
            out.append(line) if not line.startswith("/* ----") else out.append(line)
            continue
        pre, name, val, sp, rest = m.groups()
        note = ""
        if name.startswith("ES_PATH_"):
            ptr = mapped["ES_APP_PTR"]
            out.append(f'#define {name:<20} "{val.strip(chr(34)).replace("0xC8B30", "0x%X" % ptr)}"')
            continue
        if name == "ES_SCENE_WORD":
            out.append(line.replace("  /* where the scene id lands with the 1.00 data */", "  /* a fallback only (the pointer at ES_APP_PTR is read first); KR value, not measured here */"))
            continue
        if val.startswith('"'):
            out.append(line)
            continue
        bare = val.rstrip("uU")
        v = int(bare, 16)
        r = rows.get(v)
        if name in ov:
            new, why = ov[name]
            note = why
        elif name.startswith("ES_O_") and r is None:
            new, note = v, NOTES.get(name, "")
        elif r is None or r["target"] is None:
            raise SystemExit(f"{key}: {name} {v:#x} has no match and no override")
        else:
            new = r["target"]
            st = r["status"]
            if name.startswith("ES_O_"):
                new = v                      # offsets: same ("stable"), the match's target is the same number
            if name.startswith("ES_RA_") and st != "unique":
                note = f"{st} match; confirmed by the call context: the jal two words before calls {ra_callee(name)} here too, same order as KR"
                if name in NOTES:
                    note += "; " + NOTES[name]
            elif st not in ("unique", "unique(shift)", "stable"):
                note = (NOTES[name] if name in NOTES else f"{st}: {r['detail']}")
            elif name in NOTES:
                note = NOTES[name]
        mapped[name] = new
        if name.startswith("ES_FN_"):
            lit = "%08X" % new
        elif name.startswith("ES_O_"):
            lit = "0x%Xu" % new if "u" in val.lower() else "0x%X" % new
        elif val.endswith("u"):
            lit = "0x%08Xu" % new if new > 0xFFFF else "0x%Xu" % new
            lit = "0x%08Xu" % new if len(bare) >= 10 else lit
        else:
            lit = "0x%X" % new
        text = rest
        if note:
            text = (rest.replace("*/", "").rstrip() + " " if rest.startswith("/*") else "/* ") + ("-- " if rest.startswith("/*") else "") + note + " */"
        out.append(f"#define {name:<20} {lit}" + (("  " + text) if text else ""))
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    for key in EDITIONS:
        (REPO / "game/editions" / f"{key}.h").write_text(build(key))
        print("wrote", key)
