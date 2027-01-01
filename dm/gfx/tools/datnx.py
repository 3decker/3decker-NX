"""3DECKER-NX: TT Games / Double Eleven .DATNX archives (LEGO Harry Potter Collection). After seedds/nxnative's and kencalx/NX18's datnx.py (MIT); no file of the game was read here.

Little-endian:
  header (16 bytes):   u64 index offset, u64 index size
  index header (8):    i32 version (-1), u32 resource count
  records (24 each):   u64 offset, u32 0x12345678, u32 stored size, u32 decoded size, u32 flags
  hashes (4 each):     u32 hash of each resource's name
Flags 0: stored as it is; 0x04040404: a zlib-wrapped LZHAM stream with a 32 KB dictionary and its Adler-32. The names are hashes alone, so ssr_datnx.py looks into every resource."""
import struct
from romfs import open
import lzham

HEADER, INDEX_HEADER, RECORD, HASH = 16, 8, 24, 4
VERSION, MARKER = -1, 0x12345678
RAW, LZHAM = 0, 0x04040404
DICT_LOG2 = 15
MAX_INDEX, MAX_MEMBER = 64 << 20, 256 << 20


def entries(path):
    """[(number, offset, stored size, decoded size, flags)] of the archive; None for a file of another layout, ValueError for a damaged one"""
    with open(path, 'rb') as f:
        size = f.seek(0, 2)
        if size < HEADER + INDEX_HEADER: return None
        f.seek(0); at, n = struct.unpack('<QQ', f.read(HEADER))
        if at < HEADER or n < INDEX_HEADER or at > size - INDEX_HEADER: return None
        f.seek(at); version, count = struct.unpack('<iI', f.read(INDEX_HEADER))
        if version != VERSION: return None
        if n > MAX_INDEX or n > size - at: raise ValueError(f'the index ({n:#x} bytes at {at:#x}) does not fit in the file')
        if n != INDEX_HEADER + count * (RECORD + HASH): raise ValueError(f'the index has {n:#x} bytes, not those of {count} resources')
        table = f.read(n - INDEX_HEADER)
    if len(table) != n - INDEX_HEADER: raise ValueError('the index is cut short')
    out = []
    for i in range(count):
        off, marker, stored, decoded, flags = struct.unpack_from('<QIIII', table, i * RECORD)
        if marker != MARKER: raise ValueError(f'resource {i} has the marker {marker:#x}')
        if flags not in (RAW, LZHAM): raise ValueError(f'resource {i} has unknown flags ({flags:#010x})')
        if flags == RAW and stored != decoded: raise ValueError(f'resource {i} is stored as it is, in {stored:#x} bytes for {decoded:#x}')
        if decoded > MAX_MEMBER or stored > MAX_MEMBER * 2: raise ValueError(f'resource {i} has {stored:#x} bytes for {decoded:#x}')
        if stored and (off < HEADER or off > size or stored > size - off or off < at + n and off + stored > at): raise ValueError(f'resource {i} ({off:#x} + {stored:#x}) is outside the archive\'s data')
        out.append((i, off, stored, decoded, flags))
    return out


def read(f, entry):
    """One resource's bytes, from the open archive"""
    _, off, stored, decoded, flags = entry
    f.seek(off); raw = f.read(stored) if stored else b''
    if len(raw) != stored: raise ValueError('cut short')
    return raw if flags == RAW else lzham.decompress(raw, decoded, DICT_LOG2)
