"""The shader split's readers ssr_tgp0.py (Sakuna: Of Rice and Ruin's TGP0 archives) and ssr_octane.py (Toy Story 3's Octane zips), on synthetic files."""
import struct
import tempfile
import unittest
import zlib
from pathlib import Path

import lz4.block

from test_unity_text_glslc import ss


def sections(sph, seed, n=0x100, nctl=0x864):
    """(control section, code area) of a graphics stage: SPH word 0 names it (0x400 vertex, 0x1400 pixel); an nctl of no 16-byte multiple, so the code follows unaligned"""
    ctl = bytearray(nctl); ctl[:4] = ss.CTL_MAGIC; struct.pack_into('<I', ctl, 0x20, nctl); struct.pack_into('<I', ctl, 0x704, n)
    code = bytearray(n); code[:4] = ss.GFX_MAGIC; struct.pack_into('<I', code, 0x30, sph); code[0x80] = seed
    return bytes(ctl), bytes(code)


VS, PS, PS2 = sections(0x400, 1), sections(0x1400, 2), sections(0x1400, 3)


def scan(name, data):
    with tempfile.TemporaryDirectory() as t:
        p = Path(t) / name; p.write_bytes(data)
        return ss.scan_file((str(p), name))


def tgp0(files):
    body = b''.join(files.values()); tab, off = b'', 0
    for nm, d in files.items(): tab += nm.encode().ljust(0x60, b'\0') + struct.pack('<4I', off, len(d), 0, 0); off += len(d)
    return b'TGP0' + struct.pack('<HHII', 3, 2, len(files), len(body)) + tab + lz4.block.compress(body, store_size=False)


class Tgp0(unittest.TestCase):
    def test_one_vertex_stage_with_every_pixel_stage(self):
        d = tgp0({'Tex/a.nhtex': b'x' * 100, 'Shader\\Bo.nhshd': b'head' + b''.join(c + k + bytes(-len(c + k) % 4) for c, k in (VS, PS, PS2))})
        rel, keys, pairs, extra = scan('Common.arc', d)
        self.assertEqual(extra, {}); self.assertEqual(sorted(v[1] for v in keys.values()), ['ps', 'ps', 'vs'])
        self.assertTrue(all(v[0].startswith('/Common.arc/Shader\\Bo.nhshd#NHSHD@') for v in keys.values()))
        self.assertEqual({(p[0], p[1]) for p in pairs}, {(ss.skey(*VS), ss.skey(*PS)), (ss.skey(*VS), ss.skey(*PS2))})

    def test_no_shader_member_and_damage(self):
        self.assertEqual(scan('a.arc', b'TGP0' + struct.pack('<HHII', 3, 2, 1, 9) + b'a.txt'.ljust(0x60, b'\0') + bytes(16) + b'no lz4')[1:], ({}, set(), {}))
        good = tgp0({'a.nhshd': VS[0] + VS[1]})
        self.assertEqual([v[1] for v in scan('a.arc', good)[1].values()], ['vs'])   # a file of a vertex stage alone keeps it
        for bad in (good[:40], good[:-20]): self.assertEqual(scan('a.arc', bad)[3][0], 'unreadable')


def octane(files):
    local = cen = b''; base = 0x16 + sum(46 + len(n) for n in files)
    for nm, (meth, d) in files.items():
        raw = zlib.compressobj(9, zlib.DEFLATED, -15); z = raw.compress(d) + raw.flush() if meth else d
        cen += b'PK\x01\x02' + struct.pack('<HHHHHHIIIHHHHHII', 20, 20, 0, meth, 0, 0, 0, len(z), len(d), len(nm), 0, 0, 0, 0, 0, base + len(local)) + nm.encode()
        local += b'PK\x03\x04' + struct.pack('<HHHHHIIIHH', 20, 0, meth, 0, 0, 0, len(z), len(d), len(nm), 0) + nm.encode() + z
    return b'PK\x05\x06' + struct.pack('<HHHHIIH', 0, 0, len(files), len(files), len(cen), 0x16, 0) + cen + local


class Octane(unittest.TestCase):
    def test_stages_of_the_effects(self):
        fx = b'DXBC' + b''.join(k + c for c, k in (VS, PS))
        rel, keys, pairs, extra = scan('fx_new.zip', octane({'a.tfx': (8, fx), 'b.TFX': (0, b''.join(reversed(PS2))), 'c.dds': (0, b'not a shader')}))
        self.assertEqual(extra, {}); self.assertEqual(sorted(v[0].split('#')[0] + ' ' + v[1] for v in keys.values()), ['/fx_new.zip/a.tfx ps', '/fx_new.zip/a.tfx vs', '/fx_new.zip/b.TFX ps'])
        self.assertIn('#OCT@', ss.SINGLE_STAGE)

    def test_an_empty_zip_and_damage(self):
        self.assertEqual(scan('empty.zip', b'PK\x05\x06' + bytes(18))[1:], ({}, set(), {}))
        good = octane({'a.tfx': (8, VS[1] + VS[0])})
        self.assertEqual(scan('a.zip', good[:0x30])[3][0], 'unreadable')


if __name__ == '__main__':
    unittest.main()
