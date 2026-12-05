"""Collect the guest addresses the host uses in the KR 1.00 code: the --wrap list of game/CMakeLists.txt and the hex
literals in the code (comments stripped) of game/*.c. Prints/returns [{addr, kind, where, ctx}]; kinds:
wrap (a function start), text (an address inside .text: return address / call site / function), data (a global of
.data/.bss/.rodata), off (a struct offset: literal after `+` on an identifier)."""
import re
from common import *

FILES = ("host", "hle_djmax", "guest_patches", "speed", "score", "buttons", "exit_dialog", "speed_glyphs", "hfps",
         "update_overlay", "crash", "exit_text")
LIT = re.compile(r"(?<![\w.])0[xX]([0-9A-Fa-f]{2,8})[uU]?(?![\w.])")


def strip_comments(s):
    """Same length, comments and string literals blanked (keeps line numbers)."""
    out, i, n = [], 0, len(s)
    while i < n:
        if s.startswith("/*", i):
            j = s.find("*/", i + 2); j = n if j < 0 else j + 2
            out.append("".join(c if c == "\n" else " " for c in s[i:j])); i = j
        elif s.startswith("//", i):
            j = s.find("\n", i); j = n if j < 0 else j
            out.append(" " * (j - i)); i = j
        elif s[i] == '"':
            j = i + 1
            while j < n and s[j] != '"':
                j += 2 if s[j] == "\\" else 1
            out.append(s[i:j + 1] if False else '"' + " " * (j - i - 1) + '"'); i = j + 1
        else:
            out.append(s[i]); i += 1
    return "".join(out)


# literals that are not guest addresses (a value, a mask, a file magic)
NOT_ADDR = {0x10000: "size returned by sceMpegQueryMemSize", 0xFFFF: "mask", 0x2000: "pad mask (circle)",
            0x4000: "pad mask (cross)", 0x4C0DA: "DATA.TPA magic"}


def collect(text_end, data_end):
    res = []
    cm = (REPO / "game/CMakeLists.txt").read_text()
    for m in re.finditer(r"--wrap=psp_func_([0-9A-Fa-f]{8})", cm):
        res.append({"addr": int(m.group(1), 16), "kind": "wrap", "where": "game/CMakeLists.txt", "ctx": m.group(0)})
    for f in FILES:
        p = REPO / "game" / (f + ".c")
        if not p.exists():
            continue
        raw = p.read_text()
        s = strip_comments(raw)
        for m in LIT.finditer(s):
            v = int(m.group(1), 16)
            if v >= 0x08000000 or v >= data_end or v < 0x10:
                continue
            ln = s.count("\n", 0, m.start()) + 1
            before = s[max(0, m.start() - 24):m.start()].rstrip()
            line = raw.splitlines()[ln - 1].strip()
            is_off = before.endswith("+") and re.search(r"[A-Za-z_\)\]]\s*\+$", before)
            if (v < 0x1000 and not is_off) or v in NOT_ADDR:
                continue
            if is_off:
                kind = "off"
            elif v < text_end:
                kind = "text"
            else:
                kind = "data"
            res.append({"addr": v, "kind": kind, "where": f"game/{f}.c:{ln}", "ctx": line[:110]})
    return res


if __name__ == "__main__":
    import json
    for r in collect(0xCB3BC, 0x140000):
        print(f"{r['addr']:#08x} {r['kind']:5} {r['where']:28} {r['ctx']}")
