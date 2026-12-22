#!/usr/bin/env python3
"""The shader split on the 2021 layout of Camelot's archive (Mario Golf: Super Rush 4.0.0, dm/gfx/tools/cra.py Index2021), on synthetic data. Prepare on the phone stopped at
"/42: a CRA archive, and none of the game's 1 NROs ... holds its file table" every time (reports #200, #201): the boot stub's NRO was decoded and registered, but cra_jobs asked it only
for today's layout (cra.Index), never the 2021 one (cra.index falls back to it). An NRO here carries the code index_2021 looks for and a 2021 file table; an archive holds one file
scrambled as the game scrambles it. No game files needed."""
import os, struct, sys, tempfile, unittest, zlib
from unittest import mock
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, '..'))
sys.path.insert(0, os.path.join(here, '..', '..', 'gfx', 'tools'))
sys.path.insert(0, here)
os.environ.setdefault('DM_GAME', '0100C9C00E25C000')
import cra, shader_split
from test_split_cra import adrp_add, mov_w


def movk_w16(reg, imm): return 0x72a00000 | imm << 5 | reg   # movk w, #imm, lsl #16


def ldrsw_lsl2(rt, rn, rm): return 0xb8a07800 | rm << 16 | rn << 5 | rt   # ldrsw x<rt>, [x<rn>, x<rm>, lsl #2]


def enc2021(i, s): return bytes(cra.REV8[ord(c) ^ ((i & 15) + 1)] for c in s) + b'\0'


def scramble2021(path, plain):   # the inverse of cra.plain_2021
    n = len(plain); ks = (cra.keys_2021(path) * (n // 16 + 1))[:n]
    return (int.from_bytes(plain.translate(cra.REV8), 'little') ^ int.from_bytes(ks, 'little')).to_bytes(n, 'little')


class Image2021:
    """An NRO whose code reads a 2021 file table at TABLE: rows of (back, prefix length, own text, size, offset, checksum); the first row is the empty record"""
    TABLE = 0x10000

    def __init__(self, rows):
        d = bytearray(0x20000); d[0x10:0x14] = b'NRO0'; struct.pack_into('<I', d, 0x24, 0x1000)
        at = 0x100
        words = adrp_add(at, 10, self.TABLE) + [ldrsw_lsl2(12, 10, 11), mov_w(13, 0x2eca), movk_w16(13, 0xce46)]
        struct.pack_into(f'<{len(words)}I', d, at, *words)
        o = self.TABLE + 4 * len(rows)
        for i, (back, plen, text, size, off, csum) in enumerate(rows):
            struct.pack_into('<i', d, self.TABLE + 4 * i, self.TABLE - o)
            rec = bytearray(0x14)
            if size:
                struct.pack_into('<HBxIIQ', rec, 0, back, plen, size ^ cra.SIZE_2021, csum, off ^ cra.OFF_2021)
            rec = rec[:0x11]   # the u40 offset's high bytes are where the path starts
            body = bytes(rec) + (enc2021(i, text) if text else b'\0')
            d[o:o + len(body)] = body; o += (len(body) + 3) & ~3
        self.bytes = bytes(d)


class Layout2021(unittest.TestCase):
    PATH = 'model/golf/ball.bin'
    PLAIN = b'not a shader, just the file' * 3

    def archive(self, t):
        raw = scramble2021(self.PATH, self.PLAIN)
        arc = os.path.join(t, '42')
        with open(arc, 'wb') as f: f.write(shader_split.CRA + bytes(0x3fc) + raw)
        rows = [(0, 0, '', 0, 0, 0), (0, 0, 'model/golf/bag.bin', 0x10, 0x800, 0),
                (1, 11, 'ball.bin', len(self.PLAIN), 0x400, zlib.crc32(self.PLAIN) ^ cra.SUM_2021)]
        return arc, Image2021(rows).bytes

    def test_index_falls_back_to_2021(self):
        with tempfile.TemporaryDirectory() as t:
            _, nro = self.archive(t)
        with self.assertRaises(cra.Error): cra.Index(nro)   # today's layout is not there
        idx = cra.index(nro)
        self.assertIsInstance(idx, cra.Index2021)
        self.assertEqual([e[1] for e in idx.files()], ['model/golf/bag.bin', self.PATH])

    def test_cra_jobs_reads_the_2021_table(self):   # the phone's failure: the decoded NRO holds a 2021 table and cra_jobs stopped at red()
        with tempfile.TemporaryDirectory() as t, mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop('DM_NRO_DIR', None)
            arc, nro = self.archive(t)
            jobs, arcs = shader_split.cra_jobs([(arc, '42')], nros=[('nro0.nro', nro)])
            ents = [e for _, _, es in jobs for e in es]
            self.assertEqual(arcs, {arc})
            self.assertEqual([(e[1], e[5]) for e in ents], [('model/golf/bag.bin', cra.LAYOUT_2021), (self.PATH, cra.LAYOUT_2021)])
            ball = ents[1]
            with open(arc, 'rb') as f:
                self.assertEqual(cra.read(f, ball), self.PLAIN)   # unscrambled and its checksum passes
                self.assertEqual(cra.head(f, ball), self.PLAIN[:16])
            out = []
            shader_split.cra_shaders(arc, '42', (ball,), out)   # a 2021 entry goes through the worker's path
            self.assertEqual(out, [])

    def test_no_table_still_stops(self):
        with tempfile.TemporaryDirectory() as t, mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop('DM_NRO_DIR', None)
            arc, _ = self.archive(t)
            empty = bytearray(0x2000); empty[0x10:0x14] = b'NRO0'; struct.pack_into('<I', empty, 0x24, 0x1000)
            with mock.patch.object(shader_split, 'red', side_effect=SystemExit('red')) as red, self.assertRaises(SystemExit):
                shader_split.cra_jobs([(arc, '42')], nros=[('nro0.nro', bytes(empty))])
            self.assertIn('holds its file table', red.call_args[0][0])


if __name__ == '__main__':
    unittest.main()
