# 3DECKER-NX: the NVN shaders Ubisoft's Scimitar engine keeps in main's own data (scan_main: Assassin's Creed: The Ezio Collection), one stage each. Those of its .forge archives are ssr_forge's.
# From Peanuts Native's pull request #2036 (ddagent, GPL-3.0-or-later, NOTICE). Here only for a game whose profile ships no shader_map.tsv, as raw_shaders' later rules: the lists of the
# others were made without this reader.
# A reader of main's data for shader_split.py: shader_readers.py has the contract (MAIN)
import os
import re
import struct

TAG = '#SCIMITAR@'
SINGLE_STAGE = (TAG,)
CTL_MAGIC = bytes.fromhex('34127698')


def scan_main(ss, img, label):
    """A record is a header of 0x34 bytes (Assassin's Creed II, Brotherhood; 0x30 in Revelations) with {u32 control length, u32 code offset (the same), u32 code length} at its +4 and the record's
    whole length 0x10 before its end, then the control section and, right after it, the code area, at any offset. raw_shaders finds the vertex and pixel ones by their neighbours, as their code
    areas have a header; the compute ones have none, so the bytes before the control section pass for code as well as those after it, and it left both out. The header says which"""
    if CTL_MAGIC not in img or os.path.isfile(ss.GAME.table('shader_map.tsv')): return []
    out, end = [], 0
    for m in re.finditer(re.escape(CTL_MAGIC), img):
        c = m.start()
        if c < end or c < 0x30 or c + 0x708 > len(img): continue   # end: a control magic inside the record before is no record
        nctl, n = struct.unpack_from('<I', img, c + 0x20)[0], struct.unpack_from('<I', img, c + 0x704)[0]
        if not (0x760 <= nctl <= 0x880 and n >= 0x80 and c + nctl + n <= len(img)): continue
        if not any(c >= h and struct.unpack_from('<3I', img, c - h + 4) == (nctl, nctl, n) and struct.unpack_from('<I', img, c - 0x10)[0] == h + nctl + n for h in (0x34, 0x30)): continue
        ctl, code = img[c:c + nctl], img[c + nctl:c + nctl + n]
        st = ss.glslc_stage(ctl, code)
        if not st or ss.check(label, st, ctl, code): continue
        out.append((f'{label}{TAG}{c:#x}', st, ctl, code)); end = c + nctl + n
    return out
