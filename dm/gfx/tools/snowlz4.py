"""3DECKER-NX: the shader cache files of Snowdrop's SDF version 23 data slices (Starlink: Battle for Atlas), stored as raw LZ4 blocks. From nxnative's snowdrop_lz4_block and
snowdrop_lz4_shaders (seedds/nxnative f1cc3fd, MIT), with its labels; here the blocks are measured in Python and decoded by lz4. ssr_snowdrop.py calls it."""
import re
import struct

SLICE = b'BERG' + struct.pack('<I', 23)
MAGIC = b'\x91\xd9\xcd\xbb'
HEADER = struct.Struct('<4s4I')   # magic, kind, 0, the length after the header, 0
BLOCK = 0x10000   # a block decoded, at most
WORST = BLOCK + BLOCK // 255 + 16   # and stored, at most
MAX_CACHE = 16 << 20


def _length(d, pos, n):
    if n == 15:
        while True:
            extra = d[pos]; pos += 1; n += extra
            if extra != 255: break
    return n, pos


def block_end(d, size):
    """Where the raw LZ4 block at the start of d ends, by its sequences alone: it decodes to size bytes and ends in literals"""
    pos = got = 0
    while True:
        token = d[pos]; n, pos = _length(d, pos + 1, token >> 4)
        pos += n; got += n
        if pos > len(d) or got > size: raise ValueError('literal run exceeds the block')
        if got == size: return pos
        n, pos = _length(d, pos + 2, token & 15); got += n + 4
        if got >= size: raise ValueError('block ends in a match')


def prefix(d, size):
    """The first size bytes a raw LZ4 block decodes to, or all of a block of that size"""
    out, pos = bytearray(), 0
    while True:
        token = d[pos]; n, pos = _length(d, pos + 1, token >> 4)
        if pos + min(n, size - len(out)) > len(d): raise ValueError('literal run exceeds the block')
        out += d[pos:pos + min(n, size - len(out))]; pos += n
        if len(out) == size: return bytes(out)
        back = d[pos] | d[pos + 1] << 8; n, pos = _length(d, pos + 2, token & 15)
        if not 0 < back <= len(out): raise ValueError('invalid match distance')
        n = min(n + 4, size - len(out)); run = bytes(out[-back:])
        out += (run * (n // back + 1))[:n]
        if len(out) == size: return bytes(out)


def cache(d, start, size):
    """A cache file of size bytes: blocks of 64 KiB decoded, one after another with no lengths between them → (its bytes, where it ends)"""
    import lz4.block   # here, so that a split without these slices does not need it
    parts, pos = [], start
    for at in range(0, size, BLOCK):
        n = min(BLOCK, size - at); w = bytes(d[pos:pos + WORST]); end = block_end(w, n)
        try: part = lz4.block.decompress(w[:end], uncompressed_size=n)
        except lz4.block.LZ4BlockError: part = prefix(w[:end], n)   # the library also refuses a block whose last literals are fewer than its own encoder writes
        if len(part) != n: raise ValueError(f'a block of {len(part)} bytes, not {n}')
        parts.append(part); pos += end
    return b''.join(parts), pos


def shaders(ss, d, label):
    """The shader objects of a version 23 slice's cache files. The first block has the cache magic in its first literals; its header, decoded and checked first, gives the length. A
    candidate that does not hold is a magic in another asset; a cache file that does not decode is said and left out"""
    end = len(SLICE)
    for m in re.finditer(re.escape(MAGIC), d):
        start = m.start() - 1
        if start < end or not 4 <= d[start] >> 4 < 15: continue
        try: magic, _, zero, body, last = HEADER.unpack(prefix(bytes(d[start:start + 0x100]), HEADER.size))
        except (IndexError, ValueError): continue
        if magic != MAGIC or zero or last or body < 0x760: continue
        where, size = f'{label}#SNOWDROP@{start:#x}', body + HEADER.size
        if size > min(MAX_CACHE, (len(d) - start) * 255): print(f'[RED] {where}: a cache file of {size:#x} bytes; left out', flush=True); continue
        try: raw, end = cache(d, start, size)
        except (IndexError, ValueError) as e: print(f'[RED] {where}: its LZ4 blocks do not decode ({e or type(e).__name__}); left out', flush=True); continue
        yield from ss.snowdrop_objects(raw, where)
