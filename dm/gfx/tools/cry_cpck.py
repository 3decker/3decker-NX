"""CryEngine's shader cache files (.fxcb / .cfxb in the .pak ZIPs of Crysis Remastered 1, 2 and 3 on Switch), for shader_split.py's scan_blob.
3DECKER-NX: from seedds/nxnative (MIT, Copyright (c) 2026 seedds, see NOTICE)"""
import re, struct

CPCK = b'CPCK'
TAG = '#CPCK'


def cry_lzss(ss, src, n, label):
    """CryEngine's LZSS (Okumura's: a flag byte per 8 items, bit set = a literal, else a 12-bit position and a 4-bit length + 3 in a 4 KB ring that starts at 4078) → n bytes.
    The ring starts filled with spaces: a record's first references reach bytes nothing wrote yet, and zeros there give a shader of another key"""
    ring, r, out, i, flags = bytearray(b' ' * 4096), 4078, bytearray(), 0, 0
    while len(out) < n and i < len(src):
        flags >>= 1
        if not flags & 0x100: flags = src[i] | 0xff00; i += 1
        if flags & 1:
            if i >= len(src): break
            out.append(src[i]); ring[r] = src[i]; r = (r + 1) & 4095; i += 1
        else:
            if i + 1 >= len(src): break
            pos, ln = src[i] | (src[i + 1] & 0xf0) << 4, (src[i + 1] & 0x0f) + 3; i += 2
            for k in range(ln):
                c = ring[(pos + k) & 4095]; out.append(c); ring[r] = c; r = (r + 1) & 4095
    if len(out) != n: ss.red(f'{label}: LZSS gives {len(out)} of {n} bytes')
    return bytes(out)


def cpck_shaders(ss, d, label):
    """'CPCK', u32 version (10), u32 entry count, u32 directory offset; the directory ends the file with 12 bytes an entry: u32 name hash, u32 size (low 24 bits; top bit =
    compressed), u32 offset. A compressed entry is its u32 decoded size and the LZSS stream. An entry holds one shader: its code area right before its control section"""
    red, field, out = ss.red, ss.field, []
    if len(d) < 16: return out
    ver, n, diroff = struct.unpack_from('<3I', d, 4)
    if ver != 10 or diroff < 16 or diroff + 12 * n != len(d): return out   # the caches' lookupdata.bin has the magic and no such directory
    for k in range(n):
        h, size, off = field(d, '<3I', diroff + 12 * k, label)
        size, packed = size & 0xffffff, size >> 31
        if off < 16 or off + size > diroff: red(f'{label}: CPCK entry {h:#010x} lies outside the data area')
        if packed and size < 4: red(f'{label}: compressed CPCK entry {h:#010x} is shorter than its 4-byte decoded size')
        e = cry_lzss(ss, d[off + 4:off + size], field(d, '<I', off, label)[0], f'{label}#{h:08x}') if packed else d[off:off + size]
        for m in re.finditer(re.escape(ss.CTL_MAGIC), e):
            c = m.start()
            if c + 0x708 > len(e): continue
            nctl, ncode = struct.unpack_from('<I', e, c + 0x20)[0], struct.unpack_from('<I', e, c + 0x704)[0]
            if not 0 < ncode <= c or c + nctl > len(e): continue
            ctl, code = bytes(e[c:c + nctl]), bytes(e[c - ncode:c])
            st = ss.glslc_stage(ctl, code)
            if st and not ss.check(label, st, ctl, code): out.append((f'{label}{TAG}{h:08x}', st, ctl, code))
    return out
