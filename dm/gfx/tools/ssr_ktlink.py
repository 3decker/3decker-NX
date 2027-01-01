# 3DECKER-NX: Koei Tecmo's LINKDATA archives with the index at their start (A.O.T. 2: Final Battle, Linkdata/LINKDATA_A.BIN): u32 0x77DF9, u32 entries, u32 alignment, u32 0, then
# 16-byte entries {u32 offset / alignment, u32 0, u32 stored length, u32 inflated length, 0 for a stored entry}. A compressed entry is u32 its inflated length, then chunks of a u32
# length and one zlib stream, to a zero length. Read whole, as before this reader, the stored entries' shaders are found and the compressed ones' are not: 29 of A.O.T. 2's.
# Each entry is read as those of Three Houses' archive are (kt_shaders). A source is /<file>#<entry>#GLSLC@<offset in the entry>.
# A reader of shader_split.py: shader_readers.py has the contract and the order
import struct
import zlib

MAGIC = struct.pack('<I', 0x77DF9)
MAGICS = ((0, MAGIC),)
JOB = None


def takes(ss, path, rel, head, args):
    _, count, align, zero = struct.unpack('<4I', head) if len(head) == 16 else (0, 0, 0, 1)
    return head[:4] == MAGIC and 0 < count < 1 << 24 and 16 <= align <= 0x10000 and not align & (align - 1) and not zero


def inflated(d, size):
    """A compressed entry's bytes, or None when it is not in that form"""
    if len(d) < 8 or struct.unpack_from('<I', d)[0] != size: return None
    out, o, got = [], 4, 0
    while got < size:
        if o + 4 > len(d): return None
        n = struct.unpack_from('<I', d, o)[0]; o += 4
        if not n or o + n > len(d): return None
        z = zlib.decompressobj()
        try: part = z.decompress(d[o:o + n], size - got + 1)
        except zlib.error: return None
        got += len(part); o += n
        if not z.eof or not part: return None
        out.append(part)
    return b''.join(out) if got == size else None


def scan(ss, path, rel, head, args, found, trees):
    with ss.open(path, 'rb') as f:
        total = f.seek(0, 2); count, align = struct.unpack_from('<2I', head, 4)
        if 16 + 16 * count > total: return None   # another file with the same first word: read whole, as any other
        f.seek(16); index = f.read(16 * count); left = []
        for i, (at, high, stored, size) in enumerate(struct.iter_unpack('<4I', index)):
            at *= align
            if high or at + stored > total: return None
            if stored < 8: continue   # empty, or a 4-byte placeholder (LINKDATA_B.BIN): no room for a shader or a compressed entry's two lengths
            f.seek(at); d = f.read(stored)
            if size:
                body = inflated(d, size)
                if body is None: left.append(i)
                else: d = body
            ss.kt_shaders(d, f'/{rel}#{i}', found)
    if left: print(f'/{rel}: {len(left)} compressed entries of {count} are in no form this reader knows (first: {left[0]}); read as they are stored', flush=True)
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
