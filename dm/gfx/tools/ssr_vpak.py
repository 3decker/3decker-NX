# 3DECKER-NX: METAL GEAR SOLID 4's shader archives (Master Collection Vol. 2: common/shaders/vfp_Switch.<n>.pak, 'VPAK' 03 00 01 00). Each shader is stored raw, at any
# offset, and again in each place that needs it: its code area, directly followed by its control section, which names its own length at +0x20 and the code area's at
# +0x704 (the layout phyre_shaders reads). Without this reader the archive went to Big Ant's (bigant_shaders), which pairs by value at aligned offsets only: it took a
# stretch of the archive for a code area, a control section inside it, and the split stopped ('the control magic appears in the code area').
# The layout after nxnative (seedds/nxnative bc517ec9, MIT); the claim and the label after igawa6/peanuts-native's open pull request #1611 (stiben7, GPL-3.0-or-later).
# The archives are hundreds of MB, so they are looked through in pieces. The label is not a single-stage tag, as the profile's tables have it: they pair main's only.
# A reader of shader_split.py: shader_readers.py has the contract and the order
import re
import struct

MAGICS = ((0, b'VPAK\x03\x00\x01\x00'),)
JOB = None
PIECE = 16 << 20
CTL_MAX = 1 << 20   # a control section's length; the game's are 0x880


def records(ss, f):
    """(code area's offset, control section, code area) of each control section in the archive that has the graphics or compute code area it names right before it, in file order"""
    total = f.seek(0, 2); f.seek(0)
    start, buf = 0, b''   # buf: the archive's bytes at start

    def at(a, b):   # its bytes a..b, from the piece when they are in it
        if start <= a and b <= start + len(buf): return buf[a - start:b - start]
        f.seek(a); return f.read(b - a)

    pos = 0
    while pos < total:
        f.seek(pos); piece = f.read(PIECE)
        if not piece: return
        tail = buf[-3:]; start, buf = pos - len(tail), tail + piece; pos += len(piece)   # a magic across two pieces is found once: 3 of its 4 bytes at most are kept
        for m in re.finditer(re.escape(ss.CTL_MAGIC), buf):
            c = start + m.start()
            if c + 0x708 > total: continue
            head = at(c, c + 0x708)
            n, k = struct.unpack_from('<I', head, 0x20)[0], c - struct.unpack_from('<I', head, 0x704)[0]
            if not 0x708 <= n <= CTL_MAX or c + n > total or not 8 <= k <= c - 0x80 or at(k, k + 4) not in (ss.GFX_MAGIC, ss.CS_MAGIC): continue
            yield k, at(c, c + n), at(k, c)


def scan(ss, path, rel, head, args, found, trees):
    bad = {}
    with ss.open(path, 'rb') as f:
        for k, ctl, code in records(ss, f):
            where = f'/{rel}#VPAK@{k:#x}'
            stage = ss.glslc_stage(ctl, code)
            why = 'no stage' if not stage else ss.check(where, stage, ctl, code) or ss.record_problem(ctl, code)
            if why: bad.setdefault(why, []).append(k); continue
            found.append((where, stage, ctl, code))
    for why, at in bad.items(): print(f'[RED] /{rel}: {len(at)} VPAK record(s), the first at {at[0]:#x}: {why}: left out', flush=True)
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees   # with no shader too: such an archive is not Big Ant's
