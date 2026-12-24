"""Synthetic dvdbnd archives (FromSoftware, Dark Souls Remastered: BHD5 index, DCX zlib entries, BND3 archives) for the shader split's tests: made up bytes in the layout
shader_split.py bdt_shaders reads, no game data."""
import random
import struct
import zlib

GLSLC, CTL, GFX = b'\x91\x68\x86\x19', b'\x34\x12\x76\x98', b'\x78\x56\x34\x12'


def output(seed, stage='ps', size=9600):
    """A GLSLC output of one stage: the header, one control section of 0x880 bytes and the code area right after it"""
    code = bytearray(size); code[:4] = GFX; struct.pack_into('<I', code, 0x30, (1 if stage == 'vs' else 5) << 10 | 1)
    code[0x90:] = (random.Random(seed).randbytes(size // 6) + b'\x07\0\x15\x4c' * size)[:size - 0x90]
    ctl = bytearray(0x880); ctl[:4] = CTL; struct.pack_into('<I', ctl, 0x20, len(ctl)); struct.pack_into('<I', ctl, 0x704, size); struct.pack_into('<I', ctl, 0x100, seed)
    d = bytearray(0x120) + ctl + code
    d[:4] = GLSLC; struct.pack_into('<I', d, 0x44, len(d)); struct.pack_into('<I', d, 0x4c, 1)
    struct.pack_into('<3I', d, 0x90, len(ctl) + size, 0x120, 0); struct.pack_into('<4I', d, 0xc0, 0, len(ctl), size, len(ctl))
    return bytes(d)


def bnd3(members, fmt=0x7c):
    """A BND3 archive of (name, data)"""
    at = 0x20 + 28 * len(members); names, table, data = b'', b'', b''
    for nm, _ in members: names += nm.encode('shift-jis') + b'\0'
    base, name_at = (at + len(names) + 15) & ~15, at
    for i, (nm, b) in enumerate(members):
        table += struct.pack('<B3xiQiIi', 0x40, len(b), base + len(data), i, name_at, len(b)); name_at += len(nm.encode('shift-jis')) + 1; data += b
    return b'BND3' + b'07D7R6\0\0' + bytes([fmt, 0, 0, 0]) + struct.pack('<ii8x', len(members), base) + table + names.ljust(base - at, b'\0') + data


def dcx(d, level=1):
    z = zlib.compress(d, level); h = bytearray(0x4c)
    h[:4] = b'DCX\0'; h[0x18:0x1c] = b'DCS\0'; struct.pack_into('>II', h, 0x1c, len(d), len(z)); h[0x24:0x2c] = b'DCP\0DFLT'; h[0x44:0x48] = b'DCA\0'; struct.pack_into('>I', h, 0x48, 8)
    return bytes(h) + z


def write(path, entries):
    """path (….bdt) and its .bhd5, from entries, an iterable of (path hash, bytes)"""
    index = []
    with open(path, 'wb') as f:
        f.write(b'BDF3'.ljust(0x10, b'\0'))
        for h, d in entries:
            index.append((h, len(d), f.tell())); f.write(d); f.write(bytes(-len(d) % 16))
    nb = 7; buckets = [[e for e in index if e[0] % nb == i] for i in range(nb)]
    at = 0x20 + 16 * nb; head, rows = b'', b''
    for b in buckets: head += struct.pack('<IIQ', len(b), 0, at + len(rows)); rows += b''.join(struct.pack('<IIQ', *e) for e in b)
    out = b'BHD5\xff\0\0\0' + struct.pack('<II', 1, at + len(rows)) + struct.pack('<IIQ', nb, 0, 0x20) + head + rows
    with open(str(path)[:-4] + '.bhd5', 'wb') as f: f.write(out)
