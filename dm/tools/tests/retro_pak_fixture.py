"""Synthetic Retro Studios packs (RFRM, SNVN) for the shader split's tests: made up bytes in the layout shader_split.py rfrm_shaders reads, no game data."""
import random
import struct


def zstd():
    try: from compression import zstd as z
    except ImportError: from backports import zstd as z
    return z


def program(seed, size):
    """A program record's two stages: ((control, code) of the vertex shader, of the pixel shader)"""
    out = []
    for st in (1, 2):   # the program header's shader type: vertex, pixel
        kind = 1 if st == 1 else 5
        code = bytearray(size); code[:4] = b'\x78\x56\x34\x12'; struct.pack_into('<I', code, 0x30, kind << 10 | 1)
        own = random.Random(seed * 4 + st).randbytes(size // 6); code[0x90:] = (own + b'\x07\0\x15\x4c' * size)[:size - 0x90]; struct.pack_into('<II', code, 0x88, seed, st)
        ctl = bytearray(0x880); ctl[:4] = b'\x34\x12\x76\x98'; struct.pack_into('<I', ctl, 0x20, len(ctl)); struct.pack_into('<I', ctl, 0x704, size); struct.pack_into('<I', ctl, 0x100, seed)
        out.append((bytes(ctl), bytes(code)))
    return out


def form(kind, data=b''): return b'RFRM' + struct.pack('<Q', len(data)) + bytes(8) + kind + struct.pack('<II', 1, 1) + data


def material(seeds, size):
    """An MTRL resource: a form whose data is a zstd stream holding an MTRL form with an SNVN chunk of one record per seed"""
    z = zstd(); recs = b''
    for s in seeds:
        (vc, vk), (pc, pk) = program(s, size)
        c = z.compress(vk + pk + vc + pc, level=1)
        recs += struct.pack('<IIBI', len(vk) + len(pk), len(vc) + len(pc), 0, len(c)) + c + bytes(44)
    chunk = b'SNVN' + struct.pack('<Q', len(recs) + 12) + struct.pack('<III', 1, 0, 0) + bytes(12) + recs
    return form(b'MTRL', z.compress(form(b'MTRL', chunk), level=1))


def write_pak(path, resources):
    """A PACK of 60-byte ADIR entries: resources, an iterable of MTRL data, after one resource of another kind"""
    res = [(b'TXTR', form(b'TXTR', bytes(64)))] + [(b'MTRL', m) for m in resources]
    off = 0x20 + 0x20 + 0x18 + 4 + 60 * len(res); table = b''
    for i, (t, m) in enumerate(res):
        table += t + struct.pack('>QQ', hash_of(path), i) + struct.pack('<IIQQQQ', 10, 10, off, len(m), len(m), 0); off += len(m)
    adir = b'ADIR' + struct.pack('<Q', 4 + len(table)) + struct.pack('<III', 1, 0, 0) + struct.pack('<I', len(res)) + table
    with open(path, 'wb') as f:
        f.write(form(b'PACK') + b'RFRM' + bytes(16) + b'TOCC' + struct.pack('<II', 4, 4) + adir)
        for _, m in res: f.write(m)


def hash_of(path): return sum(str(path).split('/')[-1].split('\\')[-1].encode()) & 0xffff

