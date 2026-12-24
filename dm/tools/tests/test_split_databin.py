"""Team Ninja's indexed databin archives (ssr_databin.py): NINJA GAIDEN 3: Razor's Edge. After nxnative's tests of its reader (MIT); synthetic data only, no game files."""
import struct
import tempfile
import unittest
import zlib
from pathlib import Path

from test_split_gzip import fz, ss
import shader_readers
import ssr_databin as db


def scan(name, data):
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp, name); p.write_bytes(data); found = []
        res = shader_readers.scan(ss, str(p), name, data[:16], (str(p), name), found, [])
        return res, found


class Databin(unittest.TestCase):
    def setUp(self):
        self.shader = fz.glslc([fz.VS]); self.want = [r[1:] for r in ss.glslc_shaders(self.shader, 'x')]
        self.assertEqual(len(self.want), 1)

    def wide(self, name, shader):
        """32-byte records: the alias table, the shader member twice, one that is no tdpack"""
        end, first = 0xb0, 0x70; pack = db.TDPACK + shader; stored, junk = zlib.compress(pack), zlib.compress(b'not a shader' * 20)
        d = bytearray(end); d[:16] = db.DATABIN; struct.pack_into('<2I', d, 0x10, 0x20, end - 0x20); struct.pack_into('<3I', d, 0x20, 4, 32, 4)
        struct.pack_into('<4I', d, 0x30, 0x50, first, first, first + 0x20)
        struct.pack_into('<Q2I', d, first, 0, len(pack), len(stored)); struct.pack_into('<Q2I', d, first + 0x20, len(stored), 240, len(junk))
        return bytes(d) + bytes((0x10000 if name == 'patchbin' else end) - end) + stored + junk

    def test_wide_records_of_base_and_update(self):
        for name in ('databin', 'patchbin'):
            with self.subTest(name=name):
                res, found = scan(name, self.wide(name, self.shader))
                self.assertIsNotNone(res)
                self.assertEqual([r[0] for r in found], [f'/{name}#1#GLSLC@0x8']); self.assertEqual([r[1:] for r in found], self.want)

    def test_more_control_magic_in_the_metadata(self):
        s = bytearray(self.shader); s[0x80:0x84] = ss.CTL_MAGIC   # outside the GPU section: the shared search alone finds no program in it
        self.assertEqual(ss.glslc_shaders(bytes(s), 'x', need=False), [])
        self.assertEqual([r[1:] for r in scan('databin', self.wide('databin', bytes(s)))[1]], self.want)

    def compact(self):
        """24-byte records: a tdpack of textures stored as it is, the shaders, a file outside the archive whose record points into its name"""
        pack, tex, name = db.TDPACK + self.shader, db.TDPACK + bytes(64), b'rom:/databin/stage/room/model.bin\0'; stored = zlib.compress(pack)
        a = 0x60; ext = a + 72; end = ext + 24 + len(name)
        d = bytearray(end); d[:16] = db.DATABIN; struct.pack_into('<2I', d, 0x10, 0x20, end - 0x20); struct.pack_into('<3I', d, 0x20, 4, 32, 4)
        struct.pack_into('<4I', d, 0x30, a, a + 24, a + 48, ext + 32)
        struct.pack_into('<Q2I', d, a + 32, 0, len(tex), len(tex)); struct.pack_into('<Q2I', d, a + 56, len(tex), len(pack), len(stored))
        struct.pack_into('<Q', d, ext, 2 ** 64 - 1); d[ext + 24:] = name
        return bytes(d) + tex + stored

    def test_compact_records(self):
        _, found = scan('databin', self.compact())
        self.assertEqual([r[0] for r in found], ['/databin#2#GLSLC@0x8']); self.assertEqual([r[1:] for r in found], self.want)

    def test_only_files_of_those_names(self):
        d = self.wide('databin', self.shader)
        self.assertTrue(db.takes(ss, '/x', 'databin/databin', d[:16], ())); self.assertFalse(db.takes(ss, '/x', 'data/other.bin', d[:16], ()))
        self.assertFalse(db.takes(ss, '/x', 'databin/databin', bytes(16), ()))

    def test_a_damaged_archive_stops_the_split(self):
        d = self.wide('databin', self.shader)
        for what, bad in (('cut index', d[:0x60]), ('cut member', d[:0x100]), ('count', d[:0x28] + b'\x05' + d[0x29:]), ('record', d[:0x34] + b'\xff' * 4 + d[0x38:]), ('length', d[:0x78] + b'\x09' + d[0x79:])):
            with self.subTest(what=what), self.assertRaisesRegex(SystemExit, 'RED'): scan('databin', bad)


if __name__ == '__main__': unittest.main()
