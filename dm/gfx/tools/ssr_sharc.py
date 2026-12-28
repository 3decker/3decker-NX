# 3DECKER-NX: GIANTS Engine's SHARC archives, version 11 (Farming Simulator 26's shared/shader_switch.sharc): one GLSLC output per LZMA member. From nxnative's sharc_shaders
# (seedds/nxnative f1cc3fd, MIT), with its labels, as in the profile's shader_map.tsv; here the file is read a member at a time.
# A reader of shader_split.py: shader_readers.py has the contract and the order
import struct

MAGICS = ((0, b'RAHS' + struct.pack('<I', 11)),)   # another version goes on to the whole-file scan, as before
JOB = None
GLSLC = b'\x91\x68\x86\x19'
MAX_TABLES = 64 << 20
MAX_MEMBER = 10_000_000   # decoded


def unlzma(data, where, ss):
    """A member: the 5 LZMA1 property bytes, then the raw stream, without an end marker"""
    import lzma   # here, so that a split without these archives does not need it
    pr = data[0]
    if pr >= 9 * 5 * 5: ss.red(f'{where}: LZMA properties out of range')
    flt = dict(id=lzma.FILTER_LZMA1, dict_size=max(4096, min(struct.unpack_from('<I', data, 1)[0], MAX_MEMBER)), lc=pr % 9, lp=pr // 9 % 5, pb=pr // 45)   # it cannot refer back past its own bytes
    try: out = lzma.LZMADecompressor(lzma.FORMAT_RAW, filters=[flt]).decompress(data[5:], max_length=MAX_MEMBER + 1)
    except (lzma.LZMAError, ValueError) as e: ss.red(f'{where}: damaged SHARC LZMA stream ({e})')
    if len(out) > MAX_MEMBER: ss.red(f'{where}: a SHARC member of more than {MAX_MEMBER:,} bytes')
    return out


def program(ss, raw, where):
    """The one GLSLC output a member starts with, by its own section header first (glslc_section), else as glslc_shaders reads it"""
    size = ss.glslc_layout(raw, 0)[0] if raw[:4] == GLSLC else 0
    if not 0 < size <= len(raw): ss.red(f'{where}: incomplete SHARC GLSLC output ({len(raw)} bytes decoded, {size} declared)')
    raw = raw[:size]; sec = ss.glslc_section(raw, 0, size)
    if sec and len(sec) == 1 and (st := ss.glslc_stage(*sec[0])) and not ss.check(where, st, *sec[0]): return [(f'{where}#GLSLC@0x0', st, *sec[0])]
    out = [s for s in ss.glslc_shaders(raw, where, need=False) if s[0].split('#GLSLC@')[1].split('#')[0] == '0x0']
    if not out: ss.red(f'{where}: no GLSLC output')
    return out


def sharc(ss, f, total, label):
    """A 0x2c-byte header gives the sizes of three tables (24, 32 and 20 bytes an entry). After them: the metadata blocks, then each shader's member, its property records (5 bytes
    each), side records (16 bytes each) and names {u8, u8 length, the name}"""
    def at(o, n, what):
        f.seek(o); b = f.read(n) if n <= total - o else b''
        if len(b) != n: ss.red(f'{label}{what} runs past the file')
        return b
    if total < 0x2c: ss.red(f'{label}: truncated SHARC header')
    header, nmeta, nshader, nnode = struct.unpack_from('<4I', at(0, 0x2c, ''), 0x10)
    if header < 0x2c: ss.red(f'{label}: SHARC header size {header:#x}')
    size = 24 * nmeta + 32 * nshader + 20 * nnode; pos = header + size
    if size > MAX_TABLES or pos > total: ss.red(f'{label}: SHARC entry tables end at {pos:#x}, the file at {total:#x}')
    tables = at(header, size, ': SHARC entry tables')
    for i in range(nmeta):
        n, props = struct.unpack_from('<IH', tables, 24 * i); pos += n + 5 * props
        if pos > total: ss.red(f'{label}: SHARC metadata {i} runs past the file')
    for i in range(nshader):
        n, props, side, names = struct.unpack_from('<3I16xI', tables, 24 * nmeta + 32 * i)
        where = f'{label}#{i}'
        if n <= 5: ss.red(f'{where}: short SHARC LZMA member')
        if n > MAX_MEMBER: ss.red(f'{where}: a SHARC member of {n:#x} stored bytes')
        data = at(pos, n, f'#{i}: SHARC compressed member'); pos += n + 5 * props + 16 * side
        if pos > total: ss.red(f'{where}: SHARC property or side records run past the file')
        for _ in range(names):
            pos += 2 + at(pos, 2, f'#{i}: SHARC name header')[1]
            if pos > total: ss.red(f'{where}: SHARC name runs past the file')
        yield from program(ss, unlzma(data, where, ss), where)


def scan(ss, path, rel, head, args, found, trees):
    with ss.open(path, 'rb') as f:
        for s in sharc(ss, f, f.seek(0, 2), '/' + rel): found.append(s)
    return rel, ss.uniq_keys(found), ss.var_pairs(found), trees
