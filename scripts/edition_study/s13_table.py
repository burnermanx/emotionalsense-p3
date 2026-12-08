#!/usr/bin/env python3
"""Rounds 49 and 51: map every address of a reference edition's table (game/editions/<ref>.h) to another build by the signature
match of s3_match.py, with that edition as the reference instead of KR. Prints one row per define; writes
~/.cache/edition_tables/<key>_match.json; with --write also game/editions/<key>.h.
  s13_table.py jp                     (ref us200, same code lineage as JP; the study folder is ~/es-v0/jp101)
  s13_table.py kr102 [--ref kr100]    s13_table.py us101 [--ref us100]   (the updates; --ref picks the table to carry over)
Addresses only; nothing derived from the game is kept in the repo."""
import json, os, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import s3_match as m

REPO = Path(__file__).resolve().parents[2]
# key -> (study folder of the build, default reference table, study folder of that reference)
PROFILES = {"jp": ("jp101", "us200", "us200"), "kr102": ("kr102", "us200", "us200"), "us101": ("us101u", "us200", "us200")}   # us200 matches the most (round 51: 49 unique of 58, kr100/us100 give 33/34)
STUDY = {"kr100": "kr100", "us100": "us101d", "us200": "us200", "jp": "jp101", "kr102": "kr102", "us101": "us101u"}
args = [a for a in sys.argv[1:] if not a.startswith("--")]
KEY = args[0]
REF = sys.argv[sys.argv.index("--ref") + 1] if "--ref" in sys.argv else PROFILES[KEY][1]
ref, tgt = m.Ed(STUDY[REF]), m.Ed(PROFILES[KEY][0])
fm = m.match_funcs(ref, tgt)
rows = []
for line in (REPO / f"game/editions/{REF}.h").read_text().splitlines():
    g = re.match(r"#define (ES_(FN|SONG|MODE|ITEM|PLAY|STYLE|SPEED|APP|TITLE|AES|CALL|RA)_\w+)\s+(0x[0-9A-Fa-f]+u?|[0-9A-Fa-f]{8})\b", line)
    if not g:
        continue
    name, val = g.group(1), g.group(3)
    a = int(val.rstrip("u"), 16 if val.startswith("0x") or len(val) == 8 else 10)
    kind = "wrap" if name.startswith("ES_FN_") else "text" if name.startswith(("ES_CALL", "ES_RA")) else "data"
    r = m.map_text(ref, tgt, fm, a) if kind != "data" else m.map_data(ref, tgt, fm, a)
    rows.append(dict(name=name, ref=a, kind=kind, status=r[0], new=r[1], detail=str(r[2])))
    print(f"{name:22s} {a:#08x} {r[0]:14s} {('%#08x' % r[1]) if r[1] is not None else '-':>9s} {r[2]}")
out = Path(f"~/.cache/edition_tables/{KEY}_match.json").expanduser()
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(rows, indent=1))
import collections
print("TOTAL", KEY, "from", REF, dict(collections.Counter(r["status"] for r in rows)))

# ---- game/editions/<key>.h from the reference's table and the match above (only with --write) ----
# per key: the edition's one-line description, its glyph rules file, the confirm button (measured), the hand-made addresses
DISC_OF = {"kr102": "kr100", "us101": "us100"}
PRO = {
 "jp": ("jp: Japan disc 1.01 (ULJM05836, DISC_VERSION 1.01, APP_VER 01.00)", "jp_glyphs.inc", (0, "measured: the menus confirm with circle like KR (the routes that press circle at the title pass with no swap)")),
 "kr102": ("kr102: Korea update 1.02 (ULKS46236, PBOOT.PBP, APP_VER 01.02)", "kr100_glyphs.inc", (0, "KR code lineage; to be measured by the routes")),
 "us101": ("us101: US update 1.01 (ULUS10538 disc 1.00, PBOOT.PBP, APP_VER 01.01)", "us100_glyphs.inc", (1, "US code lineage; to be measured by the routes")),
}
OVERRIDES = {
    "jp": {
        "ES_FN_SOUND_START_B": (0x78150, "the jal target of JP 0x1FED8, the counterpart of PSN 0x1F738 (jal 0x77C78); the match's order pick 0x78148 is the other stub. Only traces"),
        "ES_UMD_FMT_LO": (0xBB5E8, "the anti-copy check's format strings: the KR block (0xB9A00..0xB9D00) found by its first string; same 0x300 span"),
        "ES_UMD_FMT_HI": (0xBB8E8, "end of the same span"),
    },
    "kr102": {"ES_FN_SOUND_START_B": (0x7825C, "the jal target of 0x1FCB8, the counterpart of PSN 0x1F738 (jal 0x77C78); the match's order pick 0x78254 is the first of the three stubs (caller 0x171C4). Only traces")},
    "us101": {"ES_FN_SOUND_START_B": (0x78148, "the jal target of 0x1FCA8, the counterpart of PSN 0x1F738 (jal 0x77C78); the match's order pick 0x78140 is the first of the three stubs (caller 0x171B4). Only traces")},
}.get(KEY, {})
if "--write" in sys.argv:
    desc, glyphs, confirm = PRO[KEY]
    byname = {r["name"]: r for r in rows}
    src = (REPO / f"game/editions/{REF}.h").read_text()
    out = []
    appptr_old, appptr_new = byname["ES_APP_PTR"]["ref"], byname["ES_APP_PTR"]["new"]
    for line in src.splitlines():
        g = re.match(r"#define (ES_\w+)\s+(0x[0-9A-Fa-f]+u?|[0-9A-Fa-f]{8})\b(.*)", line)
        if g and (g.group(1) in byname or g.group(1) in OVERRIDES):
            name = g.group(1)
            r = byname.get(name)
            if name in OVERRIDES:
                v, why = OVERRIDES[name]
                note = why
            else:
                v = r["new"]
                note = "match from %s: %s%s" % (REF, r["status"], "" if r["status"] == "unique" else ", " + r["detail"])
            val = "%08X" % v if name.startswith("ES_FN_") else "0x%08Xu" % v
            rest = re.sub(r"\s*\*/\s*$", "", g.group(3))
            rest = re.sub(r"^\s*/\*\s*", "", rest)
            rest = re.split(r" -- |; | similar match| bracket match|, same order|\bno signature", rest)[0].strip() if name not in OVERRIDES else ""
            rest = re.sub(r"\s*\[(JP|KR102|US101):.*", "", rest)
            rest = re.sub(r"^(similar|bracket) match\s*", "", rest)      # the reference's own note on how it was matched; the new one follows
            tag = KEY.upper()
            line = "#define %-20s %s  /* %s [%s: %s] */" % (name, val, rest, tag, note) if rest else "#define %-20s %s  /* %s: %s */" % (name, val, tag, note)
        line = line.replace("%X" % appptr_old, "%X" % appptr_new) if line.startswith("#define ES_PATH") else line
        out.append(line)
    txt = "\n".join(out) + "\n"
    head_c = f"""/* {desc}. Same names as kr100.h; written by scripts/edition_study/s13_table.py
 * from {REF}.h through the signature match of s3_match.py with {REF} as the reference, then reviewed by hand.
 * Facts about the code (addresses, offsets); nothing here is game content. Each line says how it was matched. */
"""
    txt = head_c + txt[txt.index("\n\n#define ES_EDITION_KEY"):]
    txt = re.sub(r'ES_EDITION_KEY "\w+"', f'ES_EDITION_KEY "{KEY}"', txt)
    if KEY in DISC_OF:   # an update runs on its base edition's disc (psp_io_set_disc_root; docs/editions.md section 14)
        txt = txt.replace(f'#define ES_EDITION_KEY "{KEY}"', f'#define ES_EDITION_KEY "{KEY}"\n#define ES_DISC_EDITION "{DISC_OF[KEY]}"   /* the disc is the {DISC_OF[KEY].upper()} disc\'s */')
    txt = re.sub(r'editions/\w+_glyphs\.inc', "editions/" + glyphs, txt)
    if confirm:
        txt = re.sub(r"(#define ES_NATIVE_CONFIRM_CROSS \d).*", lambda m_: "#define ES_NATIVE_CONFIRM_CROSS %d   /* %s */" % confirm, txt)
    (REPO / f"game/editions/{KEY}.h").write_text(txt)
