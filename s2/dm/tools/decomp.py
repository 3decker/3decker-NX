"""Decoders nro_collect.py reads packed game modules with. The shader split has the same ones (dm/gfx/tools/shader_split.py), but cannot be imported without a game profile, and a
change to that file makes every game split its shaders again. Damaged input raises ValueError."""
# ponytail: copies of shader_split.py's yaz0, lz4_block, zs_dict_id and zs_dicts; import them from here there the next time every game is prepared again anyway
import struct


def yaz0(s, label='Yaz0'):
    """One Yaz0 stream"""
    n = int.from_bytes(s[4:8], 'big'); out = bytearray(); si = 16
    try:
        while len(out) < n:
            h = s[si]; si += 1
            for _ in range(8):
                if h & 0x80:
                    out.append(s[si]); si += 1
                else:
                    b1, b2 = s[si], s[si + 1]; si += 2
                    dist, ln = ((b1 & 15) << 8 | b2) + 1, b1 >> 4
                    if ln: ln += 2
                    else: ln = s[si] + 0x12; si += 1
                    st = len(out) - dist
                    if st < 0: raise ValueError(f'{label}: a back-reference at {si:#x} reaches {-st:#x} bytes before the start')
                    out += out[st:st + ln] if dist >= ln else (out[st:] * (ln // dist + 1))[:ln]
                if len(out) >= n: break
                h <<= 1
    except IndexError: raise ValueError(f'{label}: the Yaz0 stream ends at {len(s):#x} with {len(out):#x} of its {n:#x} bytes decoded')   # noqa: B904   (keep the IndexError as context)
    return bytes(out[:n])


def lz4_block(src, n):
    """One raw LZ4 block that decodes to exactly n bytes, or None"""
    out, i, end = bytearray(), 0, len(src)
    while True:
        if i >= end: return None   # a block ends with a sequence of literals only
        token = src[i]; i += 1
        lit = token >> 4
        if lit == 15:
            while True:
                if i >= end: return None
                lit += src[i]; i += 1
                if src[i - 1] != 255: break
        if i + lit > end or len(out) + lit > n: return None
        out += src[i:i + lit]; i += lit
        if i == end: return bytes(out) if len(out) == n else None
        if len(out) > n - 12 or i + 2 > end: return None
        offset = src[i] | src[i + 1] << 8; i += 2
        if not 0 < offset <= len(out): return None
        size = token & 15
        if size == 15:
            while True:
                if i >= end: return None
                size += src[i]; i += 1
                if src[i - 1] != 255: break
        size += 4
        if len(out) + size > n - 5: return None
        start = len(out) - offset
        out += out[start:start + size] if offset >= size else (out[start:] * (size // offset + 1))[:size]   # an overlapping match repeats the last offset bytes


def zs_dict_id(d):
    """The zstd dictionary a frame names (0: none)"""
    fhd = d[4] if len(d) > 5 and d[:4] == b'\x28\xb5\x2f\xfd' else 0
    n, o = (0, 1, 2, 4)[fhd & 3], 6 - (fhd >> 5 & 1)   # dictionary ID size; it follows the window descriptor, which single-segment frames omit
    return int.from_bytes(d[o:o + n], 'little')


def zs_dicts(sarc):
    """{ID: dictionary} of the zstd dictionaries in a SARC (Nintendo's Pack/ZsDic.pack.zs, unpacked)"""
    hl, _, _, data = struct.unpack_from('<HHII', sarc, 4)
    n = struct.unpack_from('<H', sarc, hl + 6)[0]; out = {}
    for i in range(n):
        s, e = struct.unpack_from('<II', sarc, hl + 12 + 16 * i + 8); m = sarc[data + s:data + e]
        if m[:4] == b'\x37\xa4\x30\xec' and len(m) > 8: out[struct.unpack_from('<I', m, 4)[0]] = m
    return out
