#!/usr/bin/env python3
"""Round 49: map every address of game/editions/us200.h (PSN 2.00, same code lineage as JP) to the JP build by the signature
match of s3_match.py, with us200 as the reference instead of KR. Prints one row per define; writes ~/.cache/round49/jp_match.json.
Addresses only; nothing derived from the game is kept in the repo."""
import json, os, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import s3_match as m

REPO = Path(__file__).resolve().parents[2]
ref, tgt = m.Ed("us200"), m.Ed("jp101")
fm = m.match_funcs(ref, tgt)
rows = []
for line in (REPO / "game/editions/us200.h").read_text().splitlines():
    g = re.match(r"#define (ES_(FN|SONG|MODE|ITEM|PLAY|STYLE|SPEED|APP|TITLE|AES|CALL|RA)_\w+)\s+(0x[0-9A-Fa-f]+u?|[0-9A-Fa-f]{8})\b", line)
    if not g:
        continue
    name, val = g.group(1), g.group(3)
    a = int(val.rstrip("u"), 16 if val.startswith("0x") or len(val) == 8 else 10)
    kind = "wrap" if name.startswith("ES_FN_") else "text" if name.startswith(("ES_CALL", "ES_RA")) else "data"
    r = m.map_text(ref, tgt, fm, a) if kind != "data" else m.map_data(ref, tgt, fm, a)
    rows.append(dict(name=name, us200=a, kind=kind, status=r[0], jp=r[1], detail=str(r[2])))
    print(f"{name:22s} {a:#08x} {r[0]:14s} {('%#08x' % r[1]) if r[1] is not None else '-':>9s} {r[2]}")
Path("~/.cache/round49/jp_match.json").expanduser().write_text(json.dumps(rows, indent=1))

# ---- game/editions/jp.h from us200.h and the match above (only with --write) ----
OVERRIDES = {
    "ES_FN_SOUND_START_B": (0x78150, "the jal target of JP 0x1FED8, the counterpart of PSN 0x1F738 (jal 0x77C78); the match's order pick 0x78148 is the other stub. Only traces"),
    "ES_UMD_FMT_LO": (0xBB5E8, "the anti-copy check's format strings: the KR block (0xB9A00..0xB9D00) found by its first string; same 0x300 span"),
    "ES_UMD_FMT_HI": (0xBB8E8, "end of the same span"),
}
if "--write" in sys.argv:
    byname = {r["name"]: r for r in rows}
    src = (REPO / "game/editions/us200.h").read_text()
    out = []
    appptr_old, appptr_new = byname["ES_APP_PTR"]["us200"], byname["ES_APP_PTR"]["jp"]
    for line in src.splitlines():
        g = re.match(r"#define (ES_\w+)\s+(0x[0-9A-Fa-f]+u?|[0-9A-Fa-f]{8})\b(.*)", line)
        if g and (g.group(1) in byname or g.group(1) in OVERRIDES):
            name = g.group(1)
            r = byname.get(name)
            if name in OVERRIDES:
                v, why = OVERRIDES[name]
                note = why
            else:
                v = r["jp"]
                note = "match from us200: %s%s" % (r["status"], "" if r["status"] == "unique" else ", " + r["detail"])
            val = "%08X" % v if name.startswith("ES_FN_") else "0x%08Xu" % v
            rest = re.sub(r"\s*\*/\s*$", "", g.group(3))
            rest = re.sub(r"^\s*/\*\s*", "", rest)
            rest = re.split(r" -- |; | similar match| bracket match|, same order|\bno signature", rest)[0].strip() if name not in OVERRIDES else ""
            rest = re.sub(r"\s*\[JP:.*", "", rest)
            line = "#define %-20s %s  /* %s [JP: %s] */" % (name, val, rest, note) if rest else "#define %-20s %s  /* JP: %s */" % (name, val, note)
        line = line.replace("%X" % appptr_old, "%X" % appptr_new) if line.startswith("#define ES_PATH") else line
        out.append(line)
    txt = "\n".join(out) + "\n"
    head = """/* jp: Japan disc 1.01 (ULJM05836, DISC_VERSION 1.01, APP_VER 01.00). Same names as kr100.h; written by scripts/edition_study/s13_jp.py
 * from us200.h (JP and the PSN build share a code lineage) through the signature match of s3_match.py with us200 as the reference, then
 * reviewed by hand. Facts about the code (addresses, offsets); nothing here is game content. Each line says how it was matched. */
"""
    txt = head + txt[txt.index("\n\n#define ES_EDITION_KEY"):]
    txt = txt.replace('ES_EDITION_KEY "us200"', 'ES_EDITION_KEY "jp"').replace("us200_glyphs.inc", "jp_glyphs.inc")
    txt = re.sub(r"(#define ES_NATIVE_CONFIRM_CROSS 1).*", r"#define ES_NATIVE_CONFIRM_CROSS 0   /* measured: the menus confirm with circle like KR (the routes that press circle at the title pass with no swap) */", txt)
    (REPO / "game/editions/jp.h").write_text(txt)
