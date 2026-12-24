"""3DECKER-NX: Ubisoft's Scimitar .forge archives of Nintendo Switch games, versions 25, 27, 28 and 31, for shader_split.py (ssr_forge.py). The layouts and the reading of them come
from nxnative's dm/gfx/tools/forge.py (seedds/nxnative, 47b82b10, MIT, NOTICE); the bounds are checked here for any file, and an entry is read with one slice, so a direct NSP works.
· The file: 'scimitar\\0', u32 version, i64 offset of the data header {u32 entry count, ..., i64 first table offset at +0x20 (+0x24 in version 27)}. Each chained table
  {u32 rows, u32, i64 row offset, i64 next or -1, u32 first, u32 last, i64 name table offset, i64 data offset} points at its rows and its name records (the name at +0x2c, NUL-terminated).
· Versions 25 and 31 (Assassin's Creed: The Ezio Collection): rows {i64 offset, u32 id, u32 size without the entry's 0x1b8-byte FILEDATA header}, names 0xbc bytes apart.
  Blocks of type 4 (Oodle Mermaid) and 6 (Leviathan) hold NVN control sections, each followed by its code area.
· Version 27 (Assassin's Creed: The Rebel Collection): rows {i64 offset, u64 id, u32 full size}, names 0xc0 bytes apart. Blocks of type 0 (LZO1X) hold whole BNSH files.
· A block: 33 AA FB 57 99 FA 04 10, u16 block version, u8 type, u32 chunk size, u16 chunk count, the chunks' {raw size, stored size} (u16 each; u32 each in block version 2, version 27
  only: Rogue), then per chunk u32 checksum and the stored bytes; equal sizes are stored as they are.
· Version 28 (Anvil: Immortals Fenyx Rising; anvil_entries, anvil_blocks), after Polar's dm/gfx/tools/forge.py (hidayat077/Polar, MIT, NOTICE): the data header has the entry count at +0
  and at +0x34 the offset of one table of rows {u64 offset, u64 file data id, u32 stored size}. An entry is raw, or blocks of version 3: the 8-byte magic, u16 3, u8 type, u32 chunk size,
  u32 chunk count, the chunks' {u32 raw size, u32 stored size}, then per chunk u32 checksum and the stored bytes. Type 10 is Oodle (Mermaid / Selkie); the shaders are GPUCODEONLY blobs.
Any other version is left to the whole-file scan."""
import struct

MAGIC, BLOCK = b'scimitar\0', bytes.fromhex('33aafb5799fa0410')
LZO_VERSION = 27
VERSIONS = frozenset((25, LZO_VERSION, 31))
ANVIL_VERSION = 28
ANVIL_OODLE = 10
TYPES = {25: {4: 'Mermaid', 6: 'Leviathan'}, 31: {4: 'Mermaid', 6: 'Leviathan'}, LZO_VERSION: {0: 'LZO1X'}}
NAME_AT, NAME_MAX = 0x2c, 0x80
ENTRY_HEAD = 0x1b8
MAX_ENTRIES = 1 << 20    # of one archive: The Rebel Collection's largest have some thousands
MAX_ENTRY = 1 << 30      # an entry is read in one piece
MAX_BLOCK = 1 << 29      # what one block may decode to
CTL_MAGIC, GFX_MAGIC, CS_MAGIC = bytes.fromhex('34127698'), bytes.fromhex('78563412'), bytes.fromhex('79563412')


def version(head):
    """The version of a .forge from its first 13 bytes, or None for another file"""
    return struct.unpack_from('<I', head, 9)[0] if len(head) >= 13 and head[:9] == MAGIC else None


def _at(d, off, size, what):
    if not (0 <= off <= len(d) and 0 <= size <= len(d) - off): raise ValueError(f'{what}: {size:#x} bytes at {off:#x} are outside the file')
    return bytes(d[off:off + size])


def entries(d, what='forge'):
    """The archive's entries in index order: [(offset, size with any FILEDATA header, name)]; ValueError when a table or an entry is outside the file. d: anything that slices"""
    ver = version(_at(d, 0, min(13, len(d)), what))
    if ver not in VERSIONS: raise ValueError(f'{what}: forge version {ver} is not known (known: {sorted(VERSIONS)})')
    tab_at, row, stride, extra = (0x24, struct.Struct('<qQI'), 0xc0, 0) if ver == LZO_VERSION else (0x20, struct.Struct('<qII'), 0xbc, ENTRY_HEAD)
    hdr = _at(d, struct.unpack('<q', _at(d, 13, 8, what))[0], tab_at + 8, f'{what} data header')
    count, tab = struct.unpack_from('<I', hdr)[0], struct.unpack_from('<q', hdr, tab_at)[0]
    if count > MAX_ENTRIES: raise ValueError(f'{what}: the header counts {count} entries')
    out, seen = [], set()
    while tab != -1:
        if tab in seen: raise ValueError(f'{what}: the table at {tab:#x} is chained twice')
        seen.add(tab)
        n, _, idx, tab, _, _, names, _ = struct.unpack('<IIqqIIqq', _at(d, tab, 0x30, f'{what} table'))
        if n > count - len(out): raise ValueError(f'{what}: the tables hold more than the {count} entries the header counts')
        if not n and len(seen) > count + 1: raise ValueError(f'{what}: a chain of empty tables')
        rows, recs = _at(d, idx, row.size * n, f'{what} rows'), _at(d, names, stride * n, f'{what} names')
        for i in range(n):
            off, _, size = row.unpack_from(rows, row.size * i); size += extra
            if not (0 <= off <= len(d) and size <= len(d) - off): raise ValueError(f'{what}: entry {len(out)} ({off:#x}, {size:#x} bytes) is outside the file')
            nm = recs[stride * i + NAME_AT:stride * i + NAME_AT + NAME_MAX].split(b'\0')[0].decode('latin1')
            out.append((off, size, ''.join(c if ' ' < c <= '~' and c not in '#' else '_' for c in nm)))   # the name goes into shader_map.tsv's source column
    if len(out) != count: raise ValueError(f'{what}: {len(out)} entries in the tables, the header counts {count}')
    return out


def blocks(e, ver, what='entry'):
    """The compressed blocks of an entry's bytes: [(type, [(raw size, stored size, offset in e)])]"""
    p, end, out = 0, len(e), []
    while (p := e.find(BLOCK, p)) >= 0:
        if p + 17 > end: raise ValueError(f'{what}: the block header at {p:#x} runs past the entry')
        bver, typ, chunk, n = struct.unpack_from('<HBIH', e, p + 8)
        if bver == 1: sizes = struct.Struct('<HH')
        elif bver == 2 and ver == LZO_VERSION: sizes = struct.Struct('<II')
        else: raise ValueError(f'{what}: block version {bver} at {p:#x} is not known in a version {ver} forge')
        if typ not in TYPES[ver]: raise ValueError(f'{what}: compression type {typ} at {p:#x} is not known (known: {sorted(TYPES[ver])})')
        q = p + 17 + sizes.size * n
        if q > end: raise ValueError(f'{what}: the chunk table of the block at {p:#x} runs past the entry')
        chunks, total = [], 0
        for i in range(n):
            raw, stored = sizes.unpack_from(e, p + 17 + sizes.size * i); total += raw
            # Rogue's block version 2 has 0x80040000 as its chunk size: 256 KiB. LZO1X gives at most 255 bytes a stream byte
            if bver == 2 and raw > chunk & 0x7fffffff or ver == LZO_VERSION and raw != stored and raw > 256 * stored or total > MAX_BLOCK:
                raise ValueError(f'{what}: chunk {i} of the block at {p:#x} says {stored:#x} → {raw:#x} bytes')
            if q + 4 + stored > end: raise ValueError(f'{what}: chunk {i} of the block at {p:#x} runs past the entry')
            chunks.append((raw, stored, q + 4)); q += 4 + stored
        out.append((typ, chunks)); p = q
    return out


def read(d, off, size, ver, oodle, what='entry'):
    """The entry's blocks decoded, one after the other (a large entry's are never all in memory). oodle(stream, raw size): the decoder of versions 25 and 31; version 27's is lzo1x.py's"""
    if size > MAX_ENTRY: raise ValueError(f'{what}: an entry of {size:#x} bytes')
    e = _at(d, off, size, what)
    if ver == LZO_VERSION:
        import lzo1x
        def decode(c, raw): return lzo1x.decode(c, raw, what)
    else: decode = oodle
    for _, chunks in blocks(e, ver, what):
        b = bytearray()
        for raw, stored, at in chunks:
            c = e[at:at + stored]
            if raw != stored: c = decode(c, raw)
            if len(c) != raw: raise ValueError(f'{what}: a chunk decoded to {len(c):#x} bytes, not {raw:#x}')
            b += c
        yield bytes(b)


def anvil_entries(d, what='forge'):
    """Version 28: the entries by offset: [(offset, stored size, file data id)]; ValueError when the table or an entry is outside the file"""
    if (ver := version(_at(d, 0, min(13, len(d)), what))) != ANVIL_VERSION: raise ValueError(f'{what}: forge version {ver} is not {ANVIL_VERSION}')
    hdr = _at(d, struct.unpack('<q', _at(d, 13, 8, what))[0], 0x40, f'{what} data header')
    count, tab = struct.unpack_from('<I', hdr)[0], struct.unpack_from('<q', hdr, 0x34)[0]
    if count > MAX_ENTRIES: raise ValueError(f'{what}: the header counts {count} entries')
    out = []
    for off, fid, size in struct.iter_unpack('<qQI', _at(d, tab, 20 * count, f'{what} table') if count else b''):
        if not off or size < 0x13: continue   # an empty row, or too small for a block or a shader
        if not (0 <= off <= len(d) and size <= len(d) - off): raise ValueError(f'{what}: entry {fid:#x} ({off:#x}, {size:#x} bytes) is outside the file')
        out.append((off, size, fid))
    return sorted(out)


def anvil_blocks(e, oodle, what='entry'):
    """Version 28: the entry's blocks decoded, one after the other; an entry that does not start with a block is given as it is"""
    if e[:8] != BLOCK: yield e; return
    p = 0
    while (p := e.find(BLOCK, p)) >= 0:
        if p + 19 > len(e): raise ValueError(f'{what}: the block header at {p:#x} runs past the entry')
        bver, typ, _, n = struct.unpack_from('<HBII', e, p + 8)
        if bver != 3 or not n: raise ValueError(f'{what}: block version {bver} with {n} chunks at {p:#x} is not known in a version {ANVIL_VERSION} forge')
        q = p + 19 + 8 * n
        if q > len(e): raise ValueError(f'{what}: the chunk table of the block at {p:#x} runs past the entry')
        chunks = list(struct.iter_unpack('<II', e[p + 19:q]))
        if sum(raw for raw, _ in chunks) > MAX_BLOCK: raise ValueError(f'{what}: the block at {p:#x} says it decodes to more than {MAX_BLOCK:#x} bytes')
        b = bytearray()
        for i, (raw, stored) in enumerate(chunks):
            if q + 4 + stored > len(e): raise ValueError(f'{what}: chunk {i} of the block at {p:#x} runs past the entry')
            c = e[q + 4:q + 4 + stored]; q += 4 + stored
            if raw != stored:
                if typ != ANVIL_OODLE: raise ValueError(f'{what}: compression type {typ} at {p:#x} is not known in a version {ANVIL_VERSION} forge')
                c = oodle(c, raw)
                if len(c) != raw: raise ValueError(f'{what}: a chunk decoded to {len(c):#x} bytes, not {raw:#x}')
            b += c
        yield bytes(b); p = q


def nvn_shaders(b):
    """Versions 25 and 31: the control sections of a decoded block, each with the code area right after it: [(offset, control section, code area)] and [(offset, why)] for one without
    its code area. A control magic whose length (+0x20) is no control section's is other data"""
    out, bad, c = [], [], b.find(CTL_MAGIC)
    while c >= 0:
        if c + 0x708 <= len(b) and 0x760 <= (nctl := struct.unpack_from('<I', b, c + 0x20)[0]) <= 0x880:
            n, k = struct.unpack_from('<I', b, c + 0x704)[0], c + nctl
            if b[k:k + 4] in (GFX_MAGIC, CS_MAGIC) and k + n <= len(b) and n >= 4:
                out.append((c, b[c:k], b[k:k + n])); c = b.find(CTL_MAGIC, k + n); continue
            bad.append((c, f'no code area of {n:#x} bytes right after its {nctl:#x}-byte control section'))
        c = b.find(CTL_MAGIC, c + 4)
    return out, bad
