"""3DECKER-NX: shadercache.nx (BioShock Remastered, BioShock 2 Remastered), after nxnative's test_split_shadercache.py (MIT). The file is {u32 version, u32 block count}, then per block
{u32 stored length (version 28: and u32 length), one zlib stream}; the records {16-byte header: control length, code length}, code area, control section cross the blocks.
Synthetic bytes only."""
import struct
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest import mock

from test_split_gzip import fz, ss
import ssr_shadercache as sc

BLOCK = 32768


def rec(ctl, code, more=0): return struct.pack('<4I', len(ctl) + more, len(code), 0, 0) + code + ctl + bytes(more)


def container(stream, version=13):
    parts = [stream[i:i + BLOCK] for i in range(0, len(stream), BLOCK)]
    return struct.pack('<II', version, len(parts)) + b''.join(struct.pack('<I', len(z)) + (struct.pack('<I', len(p)) if version == 28 else b'') + z for p in parts for z in [zlib.compress(p)])


VS, PS, GS = fz.VS, fz.PS, fz.stage(0x1061)
A, B, C = rec(*VS), rec(*PS, more=0x90), rec(*GS)
STREAM = bytes(BLOCK - 200) + A + B + C + B   # A crosses the first boundary; B twice is one key
WANT = {ss.skey(*x) for x in (VS, PS, GS)}


class ShaderCache(unittest.TestCase):
    def scan(self, d, rel='shadercache.nx'):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / Path(rel).name; p.write_bytes(d)
            return ss.scan_file((str(p), rel))

    def test_both_versions_give_the_records_across_blocks(self):
        at = BLOCK - 200 + 16 + len(VS[1])
        self.assertNotEqual(at // BLOCK, (at - len(VS[1])) // BLOCK)
        for version in (13, 28):
            for rel in ('shadercache.nx', 'sub/startupshadercache.nx'):
                with self.subTest(version=version, rel=rel):
                    got, keys, pairs, extra = self.scan(container(STREAM, version), rel)
                    self.assertEqual((got, set(keys), pairs, extra), (rel, WANT, set(), {}))
                    self.assertEqual(keys[ss.skey(*VS)][:2], (f'/{rel}#NXBLK@{at:#x}', 'vs'))
                    self.assertTrue(all('#NXBLK@' in v[0] for v in keys.values()))

    def test_the_stream_is_not_kept(self):
        """Past KEEP bytes the start is let go; the places and the records stay the same, wherever the blocks end"""
        stream = b''.join(bytes(5000 + 977 * i) + r for i, r in enumerate((A, B, C) * 12))
        want = list(sc.records(ss, [stream], '/s'))
        self.assertEqual(len(want), 36)
        for keep, size in ((0x2000, 1000), (0x2000, 777), (0x4000, BLOCK)):
            with self.subTest(keep=keep, size=size), mock.patch.object(sc, 'KEEP', keep):
                self.assertEqual(list(sc.records(ss, (stream[i:i + size] for i in range(0, len(stream), size)), '/s')), want)

    def test_single_stage_programs_get_a_cover(self):
        keys = self.scan(container(STREAM))[1]
        self.assertEqual(ss.separable_pairs(keys)[0], {(ss.skey(*VS), p) for p in ss.separable_pairs(keys)[1]})
        self.assertIn('#NXBLK@', ss.SINGLE_STAGE)

    def test_a_magic_with_no_record_is_left_out(self):
        self.assertEqual(list(sc.records(ss, [bytes(200) + VS[1] + VS[0]], '/s')), [])
        self.assertEqual(list(sc.records(ss, [ss.CTL_MAGIC * 600 + A[:-1]], '/s')), [])

    def test_other_files_are_read_as_before(self):
        whole = container(STREAM)
        for what, d, rel in (('name', whole, 'other.nx'), ('cut', whole[:-1], 'shadercache.nx'), ('longer', whole + b'\0', 'shadercache.nx'), ('version', struct.pack('<I', 14) + whole[4:], 'shadercache.nx'),
                             ('no shaders', container(b'not a shader cache' * 64), 'shadercache.nx'), ('count', whole[:4] + b'\xff' * 4 + whole[8:], 'shadercache.nx'), ('small', whole[:9], 'shadercache.nx')):
            with self.subTest(what): self.assertEqual(self.scan(d, rel), (rel, {}, set(), {}))

    def test_damaged_blocks_are_said(self):
        z = zlib.compress(b'hello' * 20)
        for what, d, why in (('longer', struct.pack('<4I', 28, 1, len(z), 99) + z, 'header says 99'), ('shorter', struct.pack('<4I', 28, 1, len(z), 101) + z, 'header says 101'),
                             ('cut stream', struct.pack('<3I', 13, 1, len(z) - 6) + z[:-6], 'incomplete'), ('bytes', struct.pack('<3I', 13, 1, len(z)) + z[:2] + b'\xff' * (len(z) - 2), 'invalid zlib')):
            with self.subTest(what):
                extra = self.scan(d)[3]
                self.assertEqual(extra[0], 'unreadable'); self.assertIn(why, extra[1])

    def test_a_block_cannot_grow_past_its_bound(self):
        with mock.patch.object(sc, 'MAX_BLOCK', 1000): self.assertIn('1000', self.scan(container(bytes(5000)))[3][1])


if __name__ == '__main__': unittest.main()
