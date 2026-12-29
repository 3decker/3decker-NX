# Version 4 .drp archives of Bandai Namco Studios (Pokkén Tournament DX: the 47 shaders of its fonts and effects in three of them); New Pokémon Snap's .drp are DRPF, another format (ssr_drp.py).
# The whole file is big-endian words, each XORed with a stream whose seed is the word at 0x1c, left as it is. Then: 0x60-byte header (entry count u16 at 0x16), and per entry a header of
# 0x60 bytes {name[0x40], type (u16, u16), size with the header u32, flags u16 (1: zlib), parts u16, size of the part u32} and the part {decoded size u32, data}. An 'NSNX' entry holds GLSLC outputs.
# No magic to claim: the claim is the file's name, and a file that is not such an archive goes on to the whole-file scan, as before.
# 3DECKER-NX: after seedds/nxnative bff6a92e, dm/gfx/tools/drp.py (seedds, MIT), itself after the format in TooTallNate/switch-tools packages/drp (Nathan Rajlich, MIT).
# A reader of shader_split.py: shader_readers.py has the contract and the order
import array
import struct
import sys
import zlib

MAGICS = ()
JOB = None
HEADER = 0x60
SHADERS = ((0x1000, 0x02), (0x1000, 0x18))   # the entry types that hold shaders: in each of Pokkén's archives that has one, the first entry is one


def takes(ss, path, rel, head, args): return len(args) < 3 and rel.lower().endswith('.drp') and head[:4] != ss.DRP


def sar(x, n): return ((x ^ 0x80000000) - 0x80000000 >> n) & 0xffffffff   # a shift that keeps the sign


def decode(d):
    """The words of d (from the file's start) in the clear"""
    s, = struct.unpack_from('>I', d, 0x1c); state = []
    for _ in range(4): s = (s * 0x41c64e6d + 0x3039) & 0xffffffff; state.append(s)
    a, b, c, e = state; carry = 0
    w = array.array('I', bytes(d))
    if sys.byteorder == 'little': w.byteswap()
    kept = w[7]
    for i in range(len(w)):
        t = (e ^ e << 11) & 0xffffffff
        a, b, c, e = a ^ sar(a, 19) ^ t ^ sar(t, 8), a, b, c
        w[i] ^= a & 0x7fffffff ^ carry
        carry = a << 13 & 0x80000000
    w[7] = kept
    if sys.byteorder == 'little': w.byteswap()
    return w.tobytes()


def members(ss, d, label):
    """The shader entries of a decoded archive → [(name, bytes)]"""
    out, at = [], HEADER
    for i in range(struct.unpack_from('>H', d, 0x16)[0]):
        h = ss.span(d, at, HEADER, f'{label}: entry {i}')
        where = f'{label}#{h[:0x40].split(bytes(1), 1)[0].decode("latin1")}'
        *kind, size, flags, parts, part = struct.unpack_from('>HHIHHI', h, 0x40)
        if size < HEADER: ss.red(f'{where}: an entry of {size:#x} bytes')
        body = ss.span(d, at, size, where)[HEADER:]; at += size
        if tuple(kind) not in SHADERS: continue
        if parts != 1 or part <= 4 or flags > 1: ss.red(f'{where}: {parts} parts, the first of {part:#x} bytes, flags {flags:#x}: not a layout this reader knows')
        body = ss.span(body, 0, part, where); n, = struct.unpack_from('>I', body)
        if flags:
            z = zlib.decompressobj()
            try: raw = z.decompress(body[4:], n + 1)
            except zlib.error as e: ss.red(f'{where}: {e}')
            if len(raw) != n or not z.eof: ss.red(f'{where}: its zlib stream is not {n:#x} bytes long')
        else: raw = ss.span(body, 4, n, where)
        if raw[:4] != b'NSNX': ss.red(f'{where}: a shader entry that is no NSNX')
        out.append((where, raw))
    return out


def scan(ss, path, rel, head, args, found, trees):
    with ss.open(path, 'rb') as f:
        d = f.read(2 * HEADER)
        if len(d) < 2 * HEADER or int.from_bytes(d[0x1c:0x20], 'big') >> 14 & 0xf != 4: return None
        h = decode(d)
        if any(h[4:0x14]) or not any(h[0x16:0x18]) or struct.unpack_from('>HH', h, HEADER + 0x40) not in SHADERS: return None
        d += f.read()
    if len(d) % 4: ss.red(f'/{rel}: {len(d):#x} bytes, not whole words')
    for where, raw in members(ss, decode(d), '/' + rel): found += ss.glslc_shaders(raw, where)
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
