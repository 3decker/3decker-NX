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
    table = bytes(4 * bool(features & 0x10) + 9 * bool(features & 4)) + table   # what those two features add comes first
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

    def test_features_that_add_bytes_before_the_tables(self):
        for features in (0x10, 4, 0x14, 0x30, 0x24, 0x74):
            with self.subTest(features=features): self.assertEqual(self.read(pak(features, 2)), b''.join(DATA))

    def test_an_encrypted_entry_table_is_named(self):
        with mock.patch('builtins.print') as out, self.assertRaises(SystemExit) as stop: self.read(pak(0x28))
        self.assertIn('encrypted', f'{stop.exception} {out.call_args_list}')

    def test_an_entry_that_does_not_read_costs_itself(self):
        sdf = fz.sdf(); bad = b'SDF\0' + struct.pack('<HH', 1, 1) + bytes(0x200); at = 16 + 2 * 0x30
        d = struct.pack('<4sBBHII', b'KPKA', 4, 0, 0, 2, 0) + struct.pack('<6Q', 1, at, len(bad), len(bad), 0, 0) + struct.pack('<6Q', 2, at + len(bad), len(sdf), len(sdf), 0, 0) + bad + sdf
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / 'a.pak'; p.write_bytes(d); got = []
            with mock.patch('builtins.print'): kind, why, n = ss.kpka_shaders(str(p), 'a.pak', ss.kpka_entries(str(p)), got)
        self.assertEqual((kind, n), ('unreadable', 1)); self.assertIn('#' + '0' * 15 + '1', why); self.assertEqual(len(got), 2)

    def test_unknown_feature_is_refused(self):
        with self.assertRaises(SystemExit): self.read(pak(0xa0))

    def test_cut_tables_are_named(self):
        whole, hashes = pak(0x60, 2), 16 + 0x30
        blocks = hashes + 8 + 2 * 16
        for size, table in ((10, 'truncated PAK header'), (hashes - 1, 'truncated PAK index'), (hashes + 3, 'truncated PAK hash table'), (blocks - 1, 'truncated PAK hash table'), (blocks + 4, 'truncated PAK block table'), (blocks + 8 + 15, 'invalid PAK blocks')):
            with self.subTest(size=size), self.assertRaisesRegex(SystemExit, table): self.read(whole[:size])

    def test_first_bytes_are_read_without_the_whole_entry(self):
        """3DECKER-NX: an entry's magic from its first piece, stored, deflate or zstd (every entry of the game is asked for it)"""
        data = b'SDF\0' + random.Random(670).randbytes(1 << 20); z = zlib.compressobj(9, zlib.DEFLATED, -15)
        for comp, s in enumerate((data, z.compress(data) + z.flush(), ss.zstd_mod().compress(data))):
            class Counted:
                read = 0
                def __len__(self): return len(s)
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


class SdfLayouts(unittest.TestCase):
    """3DECKER-NX (#3102, #1908, #2327): each known layout is picked for its own file, Kunitsu-Gami's (entries from +0x10, 0x58-byte record headers) too"""
    @staticmethod
    def sdf(lay, entries):   # entries: the stage slots each entry has
        base, size, lens, at = lay
        head = bytearray(base + size * len(entries)); head[:8] = struct.pack('<4sHH', b'SDF\0', 1, len(entries)); body = b''
        for i, slots in enumerate(entries):
            for s in slots:
                struct.pack_into('<Q', head, base + size * i + 0x10 + 8 * s, len(head) + len(body))
                rec = bytearray(at); struct.pack_into('<II', rec, lens, 0x20, 0x20); body += bytes(rec) + ss.CTL_MAGIC.ljust(0x20, b'\0') + bytes([s]) * 0x20
        return bytes(head) + body

    def setUp(self):   # a record's code names its slot: what the control section and the program header say of a real one
        real = ss._stage_matches; ss._stage_matches = lambda st, ctl, code: ss.SDF_STAGES[code[0]] == st
        self.addCleanup(setattr, ss, '_stage_matches', real)

    def test_each_layout(self):
        self.assertIn((0x10, 0x110, 8, 0x58), ss.SDF_LAYOUTS)
        for lay in ss.SDF_LAYOUTS:
            for entries in ([(0, 4), (0, 4), (5,)], [(4,)], [(1, 4)] * 3):
                with self.subTest(lay=lay, entries=entries): self.assertEqual(ss.sdf_layout(self.sdf(lay, entries), len(entries), 't'), lay)

    def test_no_layout(self):
        d = bytearray(self.sdf(ss.SDF_LAYOUTS[1], [(0, 4)])); d[-0x40:-0x3c] = b'none'
        with self.assertRaises(SystemExit): ss.sdf_layout(bytes(d), 1, 't')


if __name__ == '__main__':
    unittest.main()
