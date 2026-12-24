# Team Ninja's indexed databin archives (NINJA GAIDEN 3: Razor's Edge; also Sigma and Sigma 2): GLSLC outputs in the zlib-compressed 'tdpack' members of databin/databin and
# patchbin/patchbin. Its other shaders are in main, where the split's own search finds them.
# A reader of shader_split.py: shader_readers.py has the contract and the order
# 3DECKER-NX: from seedds/nxnative (MIT, Copyright (c) 2026 seedds, see NOTICE), ktgl_databin_shaders in its shader_split.py; here it reads by offset (a file inside a .nup has no
# descriptor to map), the index first and then only the members' first bytes and the tdpack ones
import re
import struct
import zlib

DATABIN = struct.pack('<4I', 1, 0x18, 1, 0)
MAGICS = ((0, DATABIN),)
JOB = None
TDPACK = b'tdpack\0\0'
GLSLC = bytes.fromhex('91688619')


def takes(ss, path, rel, head, args):
    return head[:16] == DATABIN and rel.rsplit('/', 1)[-1] in ('databin', 'patchbin')   # four small numbers are no magic of their own


def glslc(ss, body, where):
    """The GLSLC outputs of a tdpack member: some have more control magic in their metadata, so an output of one GPU section is read by its section header"""
    out, rest = [], []
    for m in re.finditer(re.escape(GLSLC), body):
        h = m.start()
        if h + 0x48 > len(body): continue
        size = ss.glslc_layout(body, h)[0]
        if not 0x760 < size <= len(body) - h: continue
        sec = ss.glslc_section(body, h, size)
        if sec and len(sec) == 1 and (st := ss.glslc_stage(*sec[0])) and not ss.check(where, st, *sec[0]): out.append((f'{where}#GLSLC@{h:#x}', st, *sec[0])); rest.append((h, h + size))
    return out + ss.glslc_shaders(body, where, need=not out, skip=rest)


def databin(ss, f, total, label):
    def at(o, n): f.seek(o); return f.read(n)
    head = at(0, 0x20)
    start, length = ss.field(head, '<2I', 0x10, label); end = start + length
    if start != 0x20 or end > total or length < 16: ss.red(f'{label}: invalid databin index range')
    d = at(0, end)
    count, table, again = ss.field(d, '<3I', start, label)
    if not count or count != again or table != 16 + count * 4 or table > length: ss.red(f'{label}: invalid databin record table')
    table_end = start + table
    # Record 0 is the alias table. A 24-byte step to the first member is the compact layout, with two words before the offset; in the 32-byte one the record starts with the offset
    skip = 0
    if count > 1:
        a, b = ss.field(d, '<2I', start + 16, label)
        if b - a == 24: skip = 8
    aligned = (end + 0xffff) & ~0xffff   # the base's payload follows the index, the update's is padded to 64 KiB
    payload = aligned if aligned <= total and not any(at(end, aligned - end)) else end
    found, seen = [], set()
    for i in range(1, count):
        record, = ss.field(d, '<I', start + 16 + i * 4, label); where = f'{label}#{i}'
        if not table_end <= record <= end - skip - 16: ss.red(f'{where}: invalid databin record offset')
        if not skip and record >= table_end + 40 and d[record - 40:record - 28] == b'\xff' * 12: continue   # a file outside the archive: its path, 40 bytes past an all-ones offset and size
        off, raw, stored = ss.field(d, '<Q2I', record + skip, where)
        if not raw: continue
        o = payload + off
        if not stored or o + stored > total:
            if skip:   # the compact layout's file outside the archive: the record points into its rom:/ name, whose descriptor has no payload offset
                n = d.rfind(b'rom:/', table_end + 24, record + 5)
                if n >= 0 and d[n - 24:n - 16] == b'\xff' * 8 and d.find(b'\0', n, record) < 0 <= d.find(b'\0', record, end): continue
            ss.red(f'{where}: invalid databin member range')
        if (o, raw, stored) in seen: continue
        seen.add((o, raw, stored))
        try:
            if raw == stored:
                if at(o, min(stored, 8)) != TDPACK: continue
                body = at(o, stored)
            else:
                if zlib.decompressobj().decompress(at(o, min(stored, 256)), 8) != TDPACK: continue
                z = zlib.decompressobj(); body = z.decompress(at(o, stored), raw + 1)
                if not z.eof or z.unused_data or len(body) != raw: ss.red(f'{where}: invalid tdpack inflated size')
        except zlib.error as e: ss.red(f'{where}: its zlib stream does not read ({e})')
        if GLSLC in body: found += glslc(ss, body, where)   # a tdpack of textures has none
    return found


def scan(ss, path, rel, head, args, found, trees):
    with ss.open(path, 'rb') as f: found += databin(ss, f, f.seek(0, 2), '/' + rel)
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
