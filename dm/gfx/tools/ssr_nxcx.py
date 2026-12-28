# 3DECKER-NX: NXCX texture archives (TSUKIHIME A piece of blue glass moon's .mrg files), looked through in pieces: they hold no shader, and read whole a large one filled the phone's
# memory. After nxnative's scan_stored_archive (seedds/nxnative f1cc3fd, MIT). The result is the whole-file scan's (shader_split.py scan_whole, scan_blob): a piece with the magic of a
# container goes back to it, and the four-byte magics that compressed textures hold by chance are looked at in the file's map.
# A reader of shader_split.py: shader_readers.py has the contract and the order
import re
import struct

NXCX = b'NXCX'
MAGICS = ((0, NXCX),)
JOB = None
GLSLC = b'\x91\x68\x86\x19'
PIECE = 16 << 20


def takes(ss, path, rel, head, args):   # not a file another reader of scan_whole decodes by its next bytes (plain_blob)
    return head[:4] == NXCX and head[12:16] == bytes(4) and head[8:12] != ss.GFX_MAGIC and head[4:8] not in (ss.ZSTD_MAGIC, ss.LZ4_FRAME_MAGIC) and not ss.SEADPRIM


def containers(ss):
    return (b'BNSH\0\0\0\0', b'SLCT\x03\x10\0\0', *(ss.MGFX + bytes([v]) for v in (5, 8, 10)), ss.NEEDLE, ss.SUMO_NX, ss.NVNSH, ss.NSGZ)


def look(ss, f, total):
    """(whether a container's magic is in the file, whether GLSLC's is, the places of control magics that may be Big Ant's, whether a code header is)"""
    strong = containers(ss); keep = max(map(len, strong)) - 1
    glslc, ctls, code, tail, at = False, [], False, b'', 0
    f.seek(0)
    while piece := f.read(PIECE):
        d = tail + piece; base = at - len(tail)
        if any(m in d for m in strong): return True, glslc, ctls, code
        glslc = glslc or GLSLC in d
        code = code or ss.GFX_MAGIC in d or ss.CS_MAGIC in d
        ctls += [base + m.start() for m in re.finditer(re.escape(ss.CTL_MAGIC), d) if m.end() > len(tail) and not (base + m.start()) & 3]
        if len(ctls) > 4096: return True, glslc, ctls, code   # no accident
        tail = d[-keep:]; at += len(piece)
    return False, glslc, ctls, code


def paired(f, total, at):
    """Whether a control magic can be a control section with a code area in the file (bigant_shaders): its code length fits"""
    if at + 0x708 > total: return False
    f.seek(at + 0x704); return struct.unpack('<I', f.read(4))[0] <= total


def scan(ss, path, rel, head, args, found, trees):
    with ss.open(path, 'rb') as f:
        total = f.seek(0, 2)
        container, glslc, ctls, code = look(ss, f, total)
        if container: return None
        if glslc:
            if getattr(getattr(f, 'raw', f), 'copies_on_fileno', False): return None   # its map would be a copy
            from romfs import mmap
            with mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as d: found += ss.glslc_shaders(d, '/' + rel, need=False)
        elif code and any(paired(f, total, c) for c in ctls): return None
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
