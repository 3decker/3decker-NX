"""shader_split.sarc_members in both byte orders, and bahs_shaders on agl's .sharcfb files, which share the BAHS mark and hold no NVN shader (Splatoon 2). Synthetic archives, no game files needed."""
import contextlib
import io
import os
import struct
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'dm/gfx/tools'))
_had = os.environ.get('DM_GAME'); os.environ['DM_GAME'] = '0100620012D6E000'   # shader_split loads a profile at import; other tests expect no default game
import shader_split as ss
if _had is None: del os.environ['DM_GAME']
else: os.environ['DM_GAME'] = _had

FILES = [('a.bin', b'first'), ('common.sharcfb', b'second one')]


def sarc(order, mark=None):
    names, entries, data = b'', b'', b''
    for n, d in FILES:
        entries += struct.pack(order + 'IIII', 0, 1 << 24 | len(names) // 4, len(data), len(data) + len(d))
        names += n.encode() + bytes(4 - len(n) % 4); data += d + bytes(-len(d) % 8)
    head = b'SFAT' + struct.pack(order + 'HHI', 12, len(FILES), 0x65) + entries + b'SFNT' + struct.pack(order + 'HH', 8, 0) + names
    at = 0x14 + len(head)
    return b'SARC' + struct.pack(order + 'H', 0x14) + (mark or struct.pack(order + 'H', 0xfeff)) + struct.pack(order + 'III', at + len(data), at, 0x01000000) + head + data


class Sarc(unittest.TestCase):
    def test_both_orders(self):
        for order in '<>': self.assertEqual(list(ss.sarc_members(sarc(order))), FILES, order)

    def test_another_mark_is_read_as_before(self): self.assertEqual(list(ss.sarc_members(sarc('<', b'\0\0'))), FILES)

    def test_a_cut_archive_is_still_refused(self):
        for order in '<>':
            with self.assertRaises((SystemExit, ValueError)), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()): list(ss.sarc_members(sarc(order)[:0x40]))


class Fallback(unittest.TestCase):
    def file(self, body=b''):
        n = 0x40 + len(body)
        return b'BAHS' + struct.pack('<II', 9, n) + bytes(12) + struct.pack('<II', 0x7fffffff, 0x7fffffff) + bytes(0x20) + body

    def test_a_fallback_file_has_no_shader(self): self.assertEqual(ss.bahs_shaders(self.file(), '/x.szs/common.sharcfb'), [])

    def test_any_other_is_still_read(self):   # a .sharcb with those fields is damaged, and so is a .sharcfb with a control section
        for d, label in ((self.file(), '/x.szs/common.sharcb'), (self.file(ss.CTL_MAGIC), '/x.szs/common.sharcfb')):
            with self.assertRaises((SystemExit, ValueError)), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()): ss.bahs_shaders(d, label)


if __name__ == '__main__': unittest.main()
