"""Function signatures for the edition study: MIPS (Allegrex) words with relocations masked.

masked words ("strict"): j/jal targets, lui immediates and the immediate of every I-type instruction whose base/source register
holds a value built from a lui (so the lui/addiu pairs, lw/sw off a lui and lui/ori all lose the address) are zeroed.
Struct offsets (lw v0, 0x1944(s0)) and branch offsets stay. "loose" words also drop branch offsets and every other immediate;
they feed the fuzzy matching and the alignment."""
import struct
from common import load_elf


def sext(x):
    return x - 0x10000 if x & 0x8000 else x


ITYPE_ARITH = {0x08, 0x09, 0x0C, 0x0D, 0x0E, 0x0A, 0x0B}         # addi addiu andi ori xori slti sltiu
MEMOPS = set(range(0x20, 0x30)) | {0x30, 0x31, 0x38, 0x39, 0x36, 0x3E, 0x32, 0x3A, 0x35, 0x3D}
BRANCH = {0x04, 0x05, 0x06, 0x07, 0x14, 0x15, 0x16, 0x17, 0x01}
SKIP_I = BRANCH | {0x0F, 0x02, 0x03}


class Image:
    def __init__(self, ed):
        b, segs = load_elf(ed)
        self.ed, self.b, self.segs = ed, b, segs
        self.text_words = None
        import re
        h = (__import__("common").OUT / ed / "gen" / "djmax_funcs.h").read_text()
        self.starts = sorted(int(x, 16) for x in re.findall(r"psp_func_([0-9A-F]{8})\(void\)", h))
        import json
        rj = json.loads((__import__("common").OUT / ed / "recomp.json").read_text())
        self.code_end = int(rj["funcs_summary"][0].split("+")[1].split()[0])       # analysed span
        self.text_size = int(rj["funcs_summary"][3].split(",")[1].split()[0])      # .text only (rodata follows)
        self.text = self.words(0, self.code_end)
        # the recompiler's function list also holds entry points that sit inside a bigger routine: when the previous piece does not
        # end with a jump (jr $ra, j, an always-taken branch) the next start is a continuation of it and the two are one function
        allst = self.starts
        ends = allst[1:] + [self.text_size]
        heads, hends, self.fn_of = [], [], {}
        for a, e in zip(allst, ends):
            if heads and not self._terminated(hends[-1]):
                hends[-1] = e
            else:
                heads.append(a)
                hends.append(e)
            self.fn_of[a] = len(heads) - 1
        self.starts, self.ends = heads, hends

    def _terminated(self, end):
        """the last two words before `end` hold a jump that ends the routine."""
        for w in self.text[end // 4 - 2:end // 4]:
            if w == 0x03E00008 or w >> 26 == 2 or (w >> 26 == 4 and (w >> 21) & 31 == 0 and (w >> 16) & 31 == 0) or w >> 26 == 0x01 and False:
                return True
        return False

    def read(self, vaddr, n):
        for va, off, fs, ms in self.segs:
            if va <= vaddr and vaddr + n <= va + fs:
                return self.b[off + vaddr - va: off + vaddr - va + n]
        return None

    def words(self, vaddr, n):
        d = self.read(vaddr, n)
        return list(struct.unpack("<%dI" % (len(d) // 4), d)) if d else []

    def func_words(self, i):
        s, e = self.starts[i], self.ends[i]
        return self.text[s // 4: e // 4]

    def func_containing(self, addr):
        import bisect
        i = bisect.bisect_right(self.starts, addr) - 1
        return i if i >= 0 and addr < self.ends[i] else -1


def analyse(words, base):
    """-> (strict, loose, refs). refs: [(insn index, address)] of every address a lui-built value reaches (addiu result or
    memory access)."""
    known = {}
    strict, loose, refs = [], [], []
    for k, w in enumerate(words):
        op = w >> 26
        rs, rt = (w >> 21) & 31, (w >> 16) & 31
        imm = w & 0xFFFF
        sw, lw = w, w
        if op in (2, 3):
            sw = lw = w & 0xFC000000
        elif op == 0x0F:
            sw = w & 0xFFFF0000
            lw = w & 0xFFFF0000
            known[rt] = imm << 16
        elif op in BRANCH:
            lw = w & 0xFFFF0000
        elif op in ITYPE_ARITH or op in MEMOPS:
            kv = known.get(rs)
            if kv is not None:
                sw = w & 0xFFFF0000
                if op in (0x08, 0x09):
                    val = (kv + sext(imm)) & 0xFFFFFFFF
                elif op == 0x0D:
                    val = kv | imm
                else:
                    val = None
                if op in MEMOPS:
                    refs.append((k, (kv + sext(imm)) & 0xFFFFFFFF))
                elif val is not None:
                    refs.append((k, val))
                    if op != 0x0D or True:
                        known[rt] = val
                if op in ITYPE_ARITH and val is None:
                    known.pop(rt, None)
            else:
                if op in ITYPE_ARITH or op in (0x20, 0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x31, 0x35, 0x36):
                    known.pop(rt, None)
            lw = w & 0xFFFF0000
        elif op == 0:
            rd = (w >> 11) & 31
            known.pop(rd, None)
        strict.append(sw)
        loose.append(lw)
    return strict, loose, refs
