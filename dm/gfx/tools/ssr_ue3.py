# An Unreal Engine 3 global shader cache (BMSG) or package (ue3_body, ue3_shaders: Batman: Arkham Knight; wide_body, wide_shaders: Mortal Kombat 11).
# A reader of shader_split.py: shader_readers.py has the contract and the order
import os, re, struct

MAGICS = ((0, b'BMSG'), (0, bytes.fromhex('c1832a9e')))
JOB = None


def takes(ss, path, rel, head, args):
    return head[:4] == b'BMSG' or ss.ue3_package(head)   # a package: the tag and a positive file version (UE3)


def scan(ss, path, rel, head, args, found, trees):
    with ss.open(path, 'rb') as f: d = f.read()
    if d[:4] == ss.UE3_TAG and os.path.basename(path).startswith('UniShaderBuffer-') and path.endswith('.upk'): found += ue3_shared_cache(ss, ss.ue3_body(d, '/' + rel), path, rel)   # XCOM 2 Collection
    elif d[:4] == ss.UE3_TAG and (w := wide_body(ss, d, '/' + rel)) is not None: found += wide_shaders(ss, w, '/' + rel)
    else: found += ss.ue3_shaders(ss.ue3_body(d, '/' + rel) if d[:4] == ss.UE3_TAG else d, '/' + rel)
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees


# 3DECKER-NX: the 64-bit package framing and the control-first records of Mortal Kombat 11 (NetherRealm's Unreal Engine 3), adapted from nx2android's nxnative/dm/gfx/tools/ue3.py and
# shader_split.py (Gnaoh Neyugn, 48fc43382, itself from seedds/nxnative 56d340099; MIT, Copyright (c) 2026 seedds, see NOTICE)
def wide_body(ss, d, label):
    """A package with 64-bit chunk tables, decoded: at 0x64 u32 compression flags (0x10), u32 region count, then per region a u32 name length and the NUL-ended name, u64 raw offset, raw
    size, stored offset, stored size and u32 chunk count, then its chunks {u64 raw offset, raw size, stored offset, stored size}. Each stored chunk is {u64 tag, block size, stored size, raw
    size}, a {u64 stored, raw size} per block and the blocks (Oodle). → the bytes before the first region followed by the regions' raw bytes; None when d has no such table (the narrow
    framing, ue3_body)"""
    size = len(d)
    if size < 0x6c: return None
    flags, count = struct.unpack_from('<II', d, 0x64)
    if flags != 0x10 or not 0 < count <= 10000: return None
    def bad(why): ss.red(f'{label}: 64-bit UE3 package: {why}')
    regions, p = [], 0x6c
    for i in range(count):
        n = struct.unpack_from('<I', d, p)[0] if p + 4 <= size else 0
        if not 1 <= n <= 1024 or p + 4 + n + 36 > size or d[p + 3 + n] != 0:
            if not i: return None   # not this table: another package whose words at 0x64 happen to look like it
            bad(f'region {i} has no name or runs past the end')
        ro, rn, so, sn, chunks = struct.unpack_from('<4QI', d, p + 4 + n); p += 4 + n + 36
        if so + sn > size or chunks > 1000000 or p + 32 * chunks > size:
            if not i: return None
            bad(f'region {i} lies outside the file')
        regions.append((ro, rn, so, sn, list(struct.iter_unpack('<4Q', d[p:p + 32 * chunks])))); p += 32 * chunks
    if regions[0][2] < p: bad('the first region overlaps the tables')
    out, raw, stored = [d[:regions[0][2]]], regions[0][0], regions[0][2]
    for ro, rn, so, sn, chunks in regions:
        if (ro, so) != (raw, stored): bad(f'a region starts at {so:#x} (raw {ro:#x}), the one before ends at {stored:#x} (raw {raw:#x})')
        for cr, un, co, cn in chunks:
            if (cr, co) != (raw, stored) or cn < 32 or co + cn > so + sn: bad(f'chunk at {co:#x}: its offsets do not follow the chunk before')
            tag, bs, cs, us = struct.unpack_from('<4Q', d, co)
            nb = (us + bs - 1) // bs if bs else 0
            if tag != 0x9e2a83c1 or not bs or us != un or nb > (cn - 32) // 16: bad(f'chunk at {co:#x}: no chunk header')
            o, left = co + 32 + 16 * nb, us
            for c, u in struct.iter_unpack('<2Q', d[co + 32:o]):
                if not c or u != min(bs, left) or o + c > co + cn: bad(f'chunk at {co:#x}: a block size does not fit')
                blk = d[o:o + c]; out.append(blk if c == u else ss.oodle(blk, u)); o += c; left -= u
            if left or o != co + cn or o - co - 32 - 16 * nb != cs: bad(f'chunk at {co:#x}: its blocks do not add up to its size')
            raw += un; stored += cn
        if (raw, stored) != (ro + rn, so + sn): bad(f'the chunks of the region at {so:#x} do not add up to its size')
    if stored != size: bad(f'{size - stored:#x} bytes after the last region')
    return b''.join(out)


def wide_shaders(ss, d, label):
    """The shader records of a decoded package: u32 control length, u32 code length, u32 0, the control length again, the control section, the code area right after it (the narrow packages'
    have the code first: ue3_shaders). The engine combines vertex and pixel shaders per draw (separable_pairs)"""
    out, end = [], 0
    for m in re.finditer(re.escape(ss.CTL_MAGIC), d):
        c = m.start()
        if c < end or c < 16 or c + 0x708 > len(d): continue
        nc, nk, zero, again = struct.unpack_from('<4I', d, c - 16)
        own, ncode = struct.unpack_from('<I', d, c + 0x20)[0], struct.unpack_from('<I', d, c + 0x704)[0]
        a = c + nc
        if zero or nc != again or not 0x760 <= own <= nc or nk != ncode or not nk or a + nk > len(d): continue
        ctl, code = d[c:a], d[a:a + nk]
        st = ss.glslc_stage(ctl, code)
        why = ss.check(label, st, ctl, code) if st else 'no stage in the code area header'
        if why: ss.red(f'{label}: shader record at {c:#x} ({st}): {why}')
        out.append((f'{label}#UE3@{c:x}', st, ctl, code)); end = a + nk
    return out


# 3DECKER-NX: XCOM 2 Collection's shared NVN buffers (UniShaderBuffer-*.upk) and the caches beside them that point into them, from seedds/nxnative e37235323's shader_split.py (seedds, MIT)
def ue3_shared_buffers(ss, d, label):
    """UE3's UniShaderBuffer export (XCOM 2, main+0xcdf770): after the UObject fields and one word come three byte arrays, each length-prefixed, holding control, code and reflection."""
    export, = ss.field(d, '<I', 8, label)
    if export < 12 or b'\x10\0\0\0UniShaderBuffer\0' not in d[:export]: ss.red(f'{label}: no UniShaderBuffer export')
    at, arrays = export + 0x30, []
    data = memoryview(d)
    for name in ('control', 'code', 'reflection'):
        size, = ss.field(data, '<I', at, f'{label}: {name} array size')
        at += 4
        arrays.append(ss.span(data, at, size, f'{label}: {name} array'))
        at += size
    if at != len(d): ss.red(f'{label}: UniShaderBuffer arrays do not fill the export')
    return arrays[0], arrays[1]


def ue3_shared_shaders(ss, d, label, controls, codes):
    """UNIS v1 cache records refer to the shared NVN buffers by offset (main+0xcca610). The reflection bytes and their offset are local to the record."""
    out, seen = [], set()
    for m in re.finditer(b'UNIS\x01\0\0\0', d):
        off = m.start()
        if off < 4 or off + 0x20 > len(d): continue
        size, _, _, nk, k, nc, c, nr, r = struct.unpack_from('<9I', d, off - 4)
        if size != 0x20 + r + nr or off + size > len(d) or k & 0xff or c & 7 or nk < 0x34 or nc < 0x760: continue
        ref = (k, nk, c, nc)
        if ref in seen: continue
        seen.add(ref)
        where = f'{label}#UE3@{off:x}'
        ctl, code = bytes(ss.span(controls, c, nc, where)), bytes(ss.span(codes, k, nk, where))
        st = ss.glslc_stage(ctl, code)
        why = ss.check(where, st, ctl, code) if st else 'no shader stage in the referenced sections'
        if why: ss.red(f'{where}: {why}')
        out.append((where, st, ctl, code))
    return out


def ue3_shared_cache(ss, d, path, rel):
    controls, codes = ue3_shared_buffers(ss, d, '/' + rel)
    platform = os.path.basename(path).removeprefix('UniShaderBuffer-').removesuffix('.upk')
    out = []
    for name in (f'GlobalShaderCache-{platform}.bin', f'RefShaderCache-{platform}.upk'):
        cache = os.path.join(os.path.dirname(path), name)
        if not ss.os.path.isfile(cache): continue
        label = '/' + os.path.join(os.path.dirname(rel), name).replace(os.sep, '/')
        with ss.open(cache, 'rb') as f: data = f.read()
        body = ss.ue3_body(data, label) if ss.ue3_package(data) else data
        out.extend(ue3_shared_shaders(ss, body, label, controls, codes))
    if not out: ss.red(f'/{rel}: no UNIS references in the sibling shader caches')
    return out
