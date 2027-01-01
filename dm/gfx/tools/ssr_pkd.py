# A Double Eleven pack (Red Dead Redemption's d11extra/langselect.pkdswitch, the language screen before the boot): GLSLC outputs in its zlib members (pkd_shaders).
# A reader of shader_split.py: shader_readers.py has the contract and the order
#
# u32 3, u32 0, u32 member count, then the members as zlib streams back to back to the file's end (the .pkiswitch beside it indexes the same offsets). The
# screen's two shaders are whole GLSLC outputs among its fonts and texts. The header is too plain to claim a file by itself, so only a .pkdswitch is read.
# 3DECKER-NX: with its .pkiswitch the pack is read through it (pki_members): LEGO Harry Potter Collection's launcher_dll/launcher.pkdswitch has members that are not compressed, where
# the walk from stream to stream stops and the pack's 13 shaders were lost. The index as seedds/nxnative and kencalx/NX18 describe it (d11_pack_shaders, MIT): u32 3, u32 0, u32 member
# count, then {u32 length, u32 stored length (0: stored as it is), u32 offset in the pack, u32 name hash} a member.
import struct
import zlib

PKD = b'\x03\x00\x00\x00\x00\x00\x00\x00'
GLSLC = b'\x91\x68\x86\x19'
MAGICS = ((0, PKD),)
JOB = None


def index_of(ss, path):   # the .pkiswitch beside a .pkdswitch, or None
    p = path[:-len('.pkdswitch')] + '.pkiswitch'
    return p if ss.os.path.exists(p) else None


def takes(ss, path, rel, head, args):
    return rel.endswith('.pkdswitch') and (head[:8] == PKD or members_of(ss, path) is not None)   # another head: only with an index that describes the pack


def members_of(ss, path):   # pki_members of the .pkiswitch beside the pack, or None
    p = index_of(ss, path)
    if not p: return None
    with ss.open(p, 'rb') as f: return pki_members(f.read(), ss.os.path.getsize(path))


def pki_members(idx, size):
    """[(offset, stored bytes, compressed, length)] of the members, once each, in the pack's order; None when the index does not describe a pack of size bytes"""
    if len(idx) < 12 or idx[:8] != PKD: return None
    n = struct.unpack_from('<I', idx, 8)[0]
    if 12 + 16 * n > len(idx): return None
    out = {}
    for k in range(n):
        length, stored, off, _ = struct.unpack_from('<4I', idx, 12 + 16 * k)
        if off + (stored or length) > size: return None
        if length: out[off] = (off, stored or length, stored not in (0, length), length)
    return [out[o] for o in sorted(out)]


def indexed_shaders(ss, d, rel, members):   # ValueError: the members are not what the index says
    found = []
    for off, n, packed, length in members:
        m = d[off:off + n]
        if packed:
            z = zlib.decompressobj()
            try: m = z.decompress(m, length + 1)   # (no more than the index says, and one byte to tell)
            except zlib.error as e: raise ValueError(f'member at {off:#x} is not a zlib stream ({e})') from e
            if len(m) != length: raise ValueError(f'member at {off:#x} has {"more" if len(m) > length else len(m)} bytes, its index says {length}')
        if GLSLC in m: found += ss.glslc_shaders(m, f'/{rel}#{"ZLIB" if packed else "RAW"}@{off:#x}', need=False)
    return found


def pkd_shaders(ss, d, rel):
    found, o, v = [], 12, memoryview(d)
    for _ in range(struct.unpack_from('<I', d, 8)[0]):
        z = zlib.decompressobj()
        try: m = z.decompress(v[o:])
        except zlib.error: ss.red(f'{rel}: member at {o:#x} is not a zlib stream; the rest of the pack is not read'); break
        if not z.eof: ss.red(f'{rel}: member at {o:#x} ends early; the rest of the pack is not read'); break
        if GLSLC in m: found += ss.glslc_shaders(m, f'/{rel}#ZLIB@{o:#x}', need=False)
        o = len(d) - len(z.unused_data)
    return found


def scan(ss, path, rel, head, args, found, trees):
    with ss.open(path, 'rb') as f: d = f.read()
    members = members_of(ss, path)
    try:
        if members is None: raise ValueError('no index that describes it')
        found += indexed_shaders(ss, d, rel, members)
    except ValueError as e:   # read as before the index was: from stream to stream, or as a file of no reader's
        if members is not None: print(f'{rel}: {e}; read without its index', flush=True)
        if head[:8] != PKD: return ss.scan_whole(path, rel, head, found, trees)
        found += pkd_shaders(ss, d, rel)
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
