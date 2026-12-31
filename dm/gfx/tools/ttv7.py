"""3DECKER-NX: TT Games' legacy DAT archives of index version -7 (LEGO Jurassic World). From hidayat077/Polar 82bb42dac (hidayat077, MIT), dm/gfx/tools/ttdat.py, its v-7 reader
and RFPK decoder alone; the .CC40TAD layouts stay with ttdat.py and ttcc4.py, so the other TT games' maps stay as they are.

The DAT's first two words (little-endian) say where the index is and its length, as for CC4. The index is little-endian: i32 version (-7), u32 file count, one 16-byte record per file
{u32 offset >> 8, u32 stored length, u32 length, u32 flags, whose high byte is the offset's low byte}, u32 name count, one 12-byte record per name {i16 link (a file's: minus its file
index; name 0 is the root), i16, u32 name offset, u32 parent}, u32 name table length, the NUL-terminated names. Only the shader members (.nnx_shaders) are read: stored, or in
headerless RFPK chunks {'RFPK', u32 stored length, u32 length}. The RFPK ops are ttdat.unref's but for a long copy with its lowest bit set, which adds 128 to the copy's length here
and 65536 to its distance there.

The archive is the player's own file and is not trusted: every count, offset and length is checked against the file or the index before it is read or allocated.
"""
import struct
from romfs import open

VERSION = -7
MAX_TABLE = 64 << 20
MAX_MEMBER = 64 << 20
MAX_PATH = 4096


def _range(offset, size, end, what):
    if offset < 0 or size < 0 or offset > end or size > end - offset:
        raise ValueError(f'{what}: range {offset:#x}+{size:#x} exceeds {end:#x} bytes')


def index_at(f):
    """(index offset, length) of a v-7 archive, or None for anything else. ValueError for a v-7 index the file cannot hold"""
    f.seek(0, 2); size = f.tell(); f.seek(0); h = f.read(8)
    if len(h) < 8: return None
    offset, length = struct.unpack('<II', h)
    if offset & 0x80000000: offset = ((offset ^ 0xffffffff) + 1) << 8
    if offset < 8 or offset > size - 12: return None
    f.seek(offset)
    if f.read(4) != struct.pack('<i', VERSION): return None
    _range(offset, length, size, 'DAT v-7 index')
    if not 16 <= length <= MAX_TABLE: raise ValueError(f'DAT v-7 index: invalid length {length}')
    return offset, length


def entries(path):
    """Shader members as (name, offset, stored length, length), in name order; None for a file that is not a v-7 archive. An invalid index is a ValueError before any member is read.
    No archive path is made on the filesystem"""
    with open(path, 'rb') as f:
        at = index_at(f)
        if at is None: return None
        offset, length = at
        f.seek(offset); data = f.read(length)
    if len(data) != length: raise ValueError('DAT v-7 index: truncated')
    count = struct.unpack_from('<I', data, 4)[0]
    _range(8, 16 * count + 4, length, 'DAT v-7 file records')
    names_at = 8 + 16 * count
    names = struct.unpack_from('<I', data, names_at)[0]
    rows_at = names_at + 4
    _range(rows_at, 12 * names + 4, length, 'DAT v-7 name records')
    strings_at = rows_at + 12 * names
    strings = struct.unpack_from('<I', data, strings_at)[0]
    base = strings_at + 4
    _range(base, strings, length, 'DAT v-7 names')
    rows = [struct.unpack_from('<hhII', data, rows_at + 12 * i) for i in range(names)]
    folders = {r[3] for r in rows[1:]}
    if any(p >= names for p in folders): raise ValueError('DAT v-7 name: parent out of bounds')
    paths = {0: ''}

    def full_path(i):
        parts, size, cur = [], 0, i
        while cur not in paths:
            _, _, at, parent = rows[cur]
            _range(at, 1, strings, 'DAT v-7 name')
            end = data.find(b'\0', base + at, base + min(strings, at + MAX_PATH + 1))
            if end < 0: raise ValueError('DAT v-7 name: unterminated or too long')
            parts.append(data[base + at:end].decode('utf-8'))
            size += len(parts[-1]) + 1
            if size > MAX_PATH or len(parts) > 256: raise ValueError(f'DAT v-7 path at name {i}: too long, or its parents loop')
            cur = parent
        full = '/'.join(([paths[cur]] if paths[cur] else []) + parts[::-1])
        if len(full) > MAX_PATH: raise ValueError(f'DAT v-7 path at name {i}: too long')
        paths[i] = full
        return full

    seen, out = set(), []
    for i in range(1, names):
        if i in folders: continue
        link = rows[i][0]
        fid = -link
        if link > 0 or fid >= count or fid in seen: raise ValueError(f'DAT v-7 name {i}: file link {link} of {count} files')
        seen.add(fid)
        full = full_path(i)
        if not full.lower().endswith('.nnx_shaders'): continue
        high, stored, raw, flags = struct.unpack_from('<IIII', data, 8 + 16 * fid)
        member = (high << 8) | (flags >> 24)
        _range(member, stored, offset, full)   # a file's bytes come before the index
        if not 0 < raw <= MAX_MEMBER: raise ValueError(f'{full}: invalid shader member length {raw}')
        if not 0 < stored <= MAX_MEMBER * 2: raise ValueError(f'{full}: invalid stored shader length {stored}')
        out.append((full, member, stored, raw))
    return out


def unrfpk(data, size, name):
    """One RFPK chunk's stream → its bytes, never more than size of them"""
    out, pos = bytearray(), 0
    while pos < len(data):
        op = data[pos]; pos += 1
        distance = match = 0
        more = 1 if op < 0x80 else 2 if op < 0xc0 else 3 if op < 0xe0 else 0
        if pos + more > len(data): raise ValueError(f'{name}: truncated RFPK command')
        if op < 0x80:
            literal, match, distance = (op >> 2) & 3, (op >> 4) + 3, ((op & 3) << 8) + data[pos] + 1
        elif op < 0xc0:
            hi, lo = data[pos], data[pos + 1]
            literal, match, distance = hi >> 6, (op & 63) + 4, ((hi & 63) << 8) + lo + 1
        elif op < 0xe0:
            literal, match, distance = (op >> 3) & 3, ((op & 7) << 7) + data[pos + 2] + 5, (data[pos] << 8) + data[pos + 1] + 1
        elif op < 0xfc:
            literal = 4 * (op - 0xdf)
        else:
            literal = op & 3
        pos += more
        if pos + literal > len(data): raise ValueError(f'{name}: truncated RFPK literals')
        if len(out) + literal + match > size: raise ValueError(f'{name}: RFPK output exceeds the chunk length')
        out += data[pos:pos + literal]; pos += literal
        if match:
            start = len(out) - distance
            if start < 0: raise ValueError(f'{name}: an RFPK copy from before the start')
            seed = out[start:start + min(distance, match)]
            repeats, tail = divmod(match, len(seed))
            out += seed * repeats + seed[:tail]
    if len(out) != size: raise ValueError(f'{name}: RFPK output disagrees with the chunk length')
    return bytes(out)


def read(f, entry):
    """A member (an entry of entries()) of the open archive → its bytes"""
    name, offset, stored, size = entry
    f.seek(offset)
    if f.read(4) != b'RFPK':
        if stored != size: raise ValueError(f'{name}: unsupported TT Games compression')
        f.seek(offset); data = f.read(size)
        if len(data) != size: raise ValueError(f'{name}: truncated stored member')
        return data
    f.seek(offset)
    left, out = stored, bytearray()
    while left:
        header = f.read(12) if left >= 12 else b''
        if len(header) != 12: raise ValueError(f'{name}: truncated RFPK header')
        magic, packed, raw = struct.unpack('<4sII', header)
        if magic != b'RFPK' or not packed or not raw or packed > min(left - 12, MAX_MEMBER) or raw > size - len(out):
            raise ValueError(f'{name}: invalid RFPK chunk header')
        data = f.read(packed)
        if len(data) != packed: raise ValueError(f'{name}: truncated RFPK chunk')
        out += data if packed == raw else unrfpk(data, raw, name)
        left -= 12 + packed
    if len(out) != size: raise ValueError(f'{name}: RFPK decoded length disagrees with the index')
    return bytes(out)
