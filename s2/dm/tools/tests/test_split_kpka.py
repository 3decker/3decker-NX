"""shader_split: the entry and block tables of an RE Engine PAK (kpka_entries, kpka_blocks), with and without the hash table between them. Synthetic files."""
import io
from pathlib import Path
import random
import struct
import sys
import tempfile
import unittest
from unittest import mock
import zlib

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'dm/tools/fuzz'))
import fuzz_shader_split as fz   # shader_split with a profile
sys.path.insert(0, str(REPO / 'dm/tools/tests'))
import test_nup_lz4b as lz
ss = fz.ss
BLOCK = 0x80000
DATA = [bytes([i]) * BLOCK for i in (1, 2)]


def pak(features, pairs=0):
    """One entry, stored: over two blocks of a block table (0x20), else right after the tables. Header, entry, hash table (0x40), block table, data"""
    table = struct.pack('<II', pairs, 0) + bytes(range(16)) * pairs if features & 0x40 else b''
    at = 16 + 0x30 + len(table); blocks = b''; where = (at, 0)   # the entry's offset field and attributes
    if features & 0x20:
        blocks = struct.pack('<II', BLOCK, 2) + b''.join(struct.pack('<Q', at + 24 + i * BLOCK | BLOCK << 42) for i in range(2)); where = (0, ss.KPKA_IN_BLOCKS)
    entry = struct.pack('<6Q', 0x1122334455667788, where[0], 2 * BLOCK, 2 * BLOCK, where[1], 0)
    return struct.pack('<4sBBHII', b'KPKA', 4, 2, features, 1, 0) + entry + table + blocks + b''.join(DATA)


class Kpka(unittest.TestCase):
    def read(self, data):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / 're_chunk_000.pak.patch_001.pak'; p.write_bytes(data)
            e, = ss.kpka_entries(str(p))
            return ss.kpka_data(data, e, blocks=ss.kpka_blocks(str(p)))

    def test_block_table_after_the_entries(self):
        self.assertEqual(self.read(pak(0x20)), b''.join(DATA))

    def test_block_table_after_a_hash_table(self):
        for pairs in (0, 1, 5):
            with self.subTest(pairs=pairs): self.assertEqual(self.read(pak(0x60, pairs)), b''.join(DATA))

    def test_hash_table_without_a_block_table(self):
        self.assertEqual(self.read(pak(0x40, 3)), b''.join(DATA))

    def test_unknown_feature_is_refused(self):
        with self.assertRaises(SystemExit): self.read(pak(0xa0))

    def test_cut_tables_are_named(self):
        whole, hashes = pak(0x60, 2), 16 + 0x30
        blocks = hashes + 8 + 2 * 16
        for size, table in ((10, 'header'), (hashes - 1, 'entry table'), (hashes + 4, 'hash table'), (blocks - 1, 'hash table'), (blocks + 4, 'block table'), (blocks + 8 + 15, 'block table')):
            with self.subTest(size=size), self.assertRaisesRegex(SystemExit, f'ends inside its {table}'): self.read(whole[:size])

    def test_first_bytes_are_read_without_the_whole_entry(self):
        """3DECKER-NX: an entry's magic from its first piece, stored, deflate or zstd (every entry of the game is asked for it)"""
        data = b'SDF\0' + random.Random(670).randbytes(1 << 20); z = zlib.compressobj(9, zlib.DEFLATED, -15)
        for comp, s in enumerate((data, z.compress(data) + z.flush(), ss.zstd_mod().compress(data))):
            class Counted:
                read = 0
                def __getitem__(self, k): self.read += k.stop - k.start; return s[k]
            d = Counted(); e = (1, 0, len(s), len(data), comp)
            self.assertEqual(ss.kpka_data(d, e, 4), data[:4]); self.assertLess(d.read, 200 << 10, comp)
            self.assertEqual(ss.kpka_data(d, e), data)
            self.assertEqual(ss.kpka_data(s, e, 300_000), data[:300_000])

    def test_an_lz4_pak_of_a_nup_is_not_decoded_into_a_file(self):
        """3DECKER-NX: each range of a PAK's entries decoded all of it into a temporary file"""
        sdf = fz.sdf(); at = 16 + 0x30
        d = struct.pack('<4sBBHII', b'KPKA', 4, 0, 0, 1, 0) + struct.pack('<6Q', 7, at, len(sdf), len(sdf), 0, 0) + sdf + b'tail' * 50_000
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / 'a.pak'; p.write_bytes(d); x = Path(td) / 'ext'; x.write_bytes(lz.lz4b(d)); ents = ss.kpka_entries(str(p)); want, got = [], []
            ss.kpka_shaders(str(p), 'a.pak', ents, want); self.assertEqual(len(want), 2)
            with mock.patch.object(ss, 'open', lambda *a: io.BufferedReader(ss.nup._Lz4b(str(x), 0, x.stat().st_size, len(d)))), \
                    mock.patch.object(ss, 'kpka_blocks', lambda _: None), mock.patch.object(ss.nup._Lz4b, 'fileno', side_effect=AssertionError('copied')):
                ss.kpka_shaders(str(p), 'a.pak', ents, got)
            self.assertEqual(got, want)


if __name__ == '__main__':
    unittest.main()
