# 3DECKER-NX: shadercache.nx and startupshadercache.nx, the shader caches of Blind Squirrel's Unreal Engine 3 ports (BioShock Remastered: version 13; BioShock 2 Remastered: version 28).
# From nxnative's shadercache_nx_framing / shadercache_nx (seedds/nxnative f1cc3fd, MIT), with its labels. Here the blocks are decoded one at a time, with the last few MB kept for the
# records that cross them: the whole cache is 182 MB decoded.
# A reader of shader_split.py: shader_readers.py has the contract and the order
import struct
import zlib

MAGICS = ((0, struct.pack('<I', 13)), (0, struct.pack('<I', 28)))
JOB = None
SINGLE_STAGE = ('#NXBLK@',)
NAMES = ('shadercache.nx', 'startupshadercache.nx')
MAX_BLOCK = 16 << 20   # a block decoded (the games': 32 KiB)
KEEP = 4 << 20         # the bytes kept before the place reached: a record's code area is not longer
CTL = 0x880            # what each control section declares at +0x20, and what the host hashes


def takes(ss, path, rel, head, args):
    return any(head.startswith(m) for _, m in MAGICS) and rel.rsplit('/', 1)[-1].lower() in NAMES   # a small number is no magic of its own


def framing(ss, f, size):
    """The bytes before each block's zlib stream: 4 {u32 stored length} (version 13), or 8 {u32 stored length, u32 length} (version 28); None when neither fills the file exactly.
    Header: u32 version, u32 block count. The table is walked without decoding anything"""
    f.seek(0); count = struct.unpack('<4xI', f.read(8))[0] if size >= 16 else 0
    if not 1 <= count <= 1 << 20: return None, 0
    for word in (4, 8):
        at = 8
        for _ in range(count):
            f.seek(at); h = f.read(word + 2)
            if len(h) < word + 2: break
            stored = struct.unpack_from('<I', h)[0]
            if word == 8 and not 1 <= struct.unpack_from('<I', h, 4)[0] <= MAX_BLOCK or stored < 8 or not ss._zlib_header(h[word:]): break
            at += word + stored
            if at > size: break
        else:
            if at == size: return word, count
    return None, 0


def blocks(ss, f, word, count, label):
    """Each block, decoded"""
    at = 8
    for i in range(count):
        where = f'{label}: block {i} at {at:#x}'
        f.seek(at); h = f.read(word); stored = struct.unpack_from('<I', h)[0]
        limit = struct.unpack_from('<I', h, 4)[0] if word == 8 else MAX_BLOCK
        dec = zlib.decompressobj()
        try: part = dec.decompress(f.read(stored), limit + 1)
        except zlib.error as e: ss.red(f'{where}: invalid zlib stream ({e})')
        if len(part) > limit or word == 8 and len(part) != limit: ss.red(f'{where}: decompresses to {len(part)} bytes or more, its header says {limit}')
        if not dec.eof: ss.red(f'{where}: incomplete zlib stream')
        yield part
        at += word + stored


def records(ss, parts, label):
    """The programs of the joined blocks: {u32 control length, u32 code length, 2 u32}, the code area, the control section; 2,622 of BioShock's cross a block. A control magic counts
    only when the header before its code area gives the same code length (else it is a coincidence in code)"""
    buf, base, off = bytearray(), 0, 0   # buf's first byte is the stream's byte base; off: where the search goes on
    for part in parts:
        buf += part
        while True:
            c = buf.find(ss.CTL_MAGIC, off - base)
            if c < 0: off = max(off, base + len(buf) - 3); break
            if c + CTL > len(buf): off = base + c; break   # its end comes with the next block
            off = base + c + 4
            n = struct.unpack_from('<I', buf, c + 0x704)[0]; start = c - n
            if n < 0x40 or start < 16: continue
            nctl, ncode = struct.unpack_from('<II', buf, start - 16)
            if ncode != n or not CTL <= nctl <= 0x1000 or buf[start:start + 4] != ss.GFX_MAGIC: continue
            ctl, code = bytes(buf[c:c + CTL]), bytes(buf[start:c]); where = f'{label}#NXBLK@{base + c:#x}'
            st = ss.sph_stage(code)
            if st is None: ss.red(f'{where}: unknown stage')
            if why := ss.check(label, st, ctl, code): ss.red(f'{where}: {why}')
            yield where, st, ctl, code
        cut = off - base - KEEP
        if cut > KEEP: del buf[:cut]; base += cut


def scan(ss, path, rel, head, args, found, trees):
    label = '/' + rel
    with ss.open(path, 'rb') as f:
        word, count = framing(ss, f, f.seek(0, 2))
        if word is None: return None   # another file of this name: read as before
        for s in records(ss, blocks(ss, f, word, count, label), label): found.append(s)
    return (rel, ss.uniq_keys(found), ss.var_pairs(found), trees) if len(found) else None
