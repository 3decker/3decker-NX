"""PhyreEngine kit archives (Unravel Two's NVNKits/Data.kit + parts, kit.py and shader_split's kit_jobs / kit_shaders), without game data.
Report #218 (3decker-NX 1.6.0): the split had no kit reader, so the phone's library lacked the game's shaders (every one is in an LZ4X entry of Data.kit.0) and nothing was drawn."""
from pathlib import Path
import os
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import kit
import shader_split as split


def lz4x(data, cut):
    """data as an LZ4X stream of two blocks split at cut, the second compressed against the first's output (matches across the block boundary)"""
    import lz4.block
    b1 = lz4.block.compress(data[:cut], store_size=False)
    b2 = lz4.block.compress(data[cut:], store_size=False, dict=data[:cut][-65536:])
    return struct.pack('<I', len(b1)) + b1 + struct.pack('<I', len(b2)) + b2


def gfx_shader():
    ctl, code = bytearray(0x760), bytearray(0x100)
    ctl[:4] = split.CTL_MAGIC
    struct.pack_into('<I', ctl, 0x20, len(ctl))
    struct.pack_into('<I', ctl, 0x704, len(code))
    code[:4] = split.GFX_MAGIC
    struct.pack_into('<I', code, 0x30, 5 << 10)   # SPH type 5: pixel
    return bytes(code + ctl)   # Phyre: the code area right before its control section


def headerless_cs():
    ctl, code = bytearray(0x760), bytearray(0x40)
    ctl[:4] = split.CTL_MAGIC
    struct.pack_into('<I', ctl, 0x20, len(ctl))
    struct.pack_into('<I', ctl, 0x704, len(code))
    struct.pack_into('<QQ', code, 0, 0x001f_0000_0000_0001, 0xe300_0000_0000_000f)   # a scheduling word, then EXIT
    struct.pack_into('<Q', code, 0x20, 0x001f_0000_0000_0001)
    return bytes(code + ctl)


def index(ents, info_off=0x40):
    head = b'kit!' + struct.pack('<3I', 1, 1, 1) + struct.pack('<QIIBI', info_off, len(ents), 1, 0, 0)
    assert len(head) == 37
    table = b''
    for flags, pak, off, zsize, size in ents:
        table += struct.pack('<IHIHQQ', flags, pak, off & 0xffffffff, off >> 32, zsize, size) + bytes(20) + struct.pack('<II', 0, 0)
    return head + bytes(info_off) + table


class KitTests(unittest.TestCase):
    def test_lz4x_matches_reach_into_the_earlier_block(self):
        a = os.urandom(5000)
        data = a + a[1000:4000] + b'tail of the entry' * 20
        z = lz4x(data, len(a))
        self.assertEqual(kit.decompress(z, len(data)), data)
        self.assertEqual(kit.decompress_pure(z), data)   # the reader without lz4.block gives the same bytes

    def test_hand_made_block_ends(self):
        a = bytes(range(100))
        b1 = bytes([0xF0, 100 - 15]) + a   # literals only
        b2 = bytes([0x0F]) + struct.pack('<H', 100) + bytes([96 - 15]) + bytes([0x50]) + b'ENDXX'   # a 100-byte match into block 1, then 5 literals
        z = struct.pack('<I', len(b1)) + b1 + struct.pack('<I', len(b2)) + b2
        self.assertEqual(kit.decompress(z, 205), a + a + b'ENDXX')
        with self.assertRaises(ValueError): kit.decompress(z[:-3], 205)   # a block cut short

    def test_index_entries(self):
        ents = [(0, 0, 0x1234, 10, 20), (1, 3, (5 << 32) | 0x10, 7, 7)]
        self.assertEqual(kit.entries(index(ents)), ents)
        with self.assertRaises(ValueError): kit.entries(b'nope' + bytes(40))
        with self.assertRaises(ValueError): kit.entries(index(ents)[:-1])

    def test_split_reads_the_parts_shaders(self):
        ryhp = b'RYHP' + bytes(60) + gfx_shader() + bytes(16) + headerless_cs() + bytes(32)
        packed = lz4x(ryhp, 0x400)
        other = b'"variables": {}' + bytes(100)
        with tempfile.TemporaryDirectory() as tmp:
            part = bytes(0x10) + packed + other
            ents = [(0, 0, 0x10, len(packed), len(ryhp)), (0, 0, 0x10 + len(packed), len(other), len(other))]
            (Path(tmp) / 'Data.kit').write_bytes(index(ents))
            (Path(tmp) / 'Data.kit.0').write_bytes(part)
            files = [(str(Path(tmp) / 'Data.kit'), 'NVNKits/Data.kit'), (str(Path(tmp) / 'Data.kit.0'), 'NVNKits/Data.kit.0')]
            jobs, taken = split.kit_jobs(files)
            self.assertEqual(taken, {p for p, _ in files})
            self.assertTrue(jobs and all(j[1] == 'NVNKits/Data.kit.0' and j[2][0] == split.KIT for j in jobs))   # the part's rel: a targeted split that wants the part runs them
            found = []
            for path, rel, (_, es) in jobs: split.kit_shaders(path, rel, es, found)
            got = {(label, st) for label, st, _, _ in found}
            self.assertEqual(got, {('/NVNKits/Data.kit.0@0x10#PHYRE@0x40', 'ps'), ('/NVNKits/Data.kit.0@0x10#PHYRE@0x8b0', 'cs')})   # the profile's source form

    def test_loose_phyre_blobs_keep_their_graphics_only(self):   # FINAL FANTASY X/X-2 and the other Phyre maps: no compute stage taken outside the kit
        d = b'RYHP' + bytes(60) + headerless_cs()
        self.assertEqual(split.phyre_shaders(d, '/x'), [])
        self.assertEqual([st for _, st, _, _ in split.phyre_shaders(d, '/x', compute=True)], ['cs'])


if __name__ == '__main__':
    unittest.main()
