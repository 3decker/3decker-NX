"""3DECKER-NX: Snowdrop's SDF version 23 slices, whose shader cache files are raw LZ4 blocks of 64 KiB decoded with no lengths between them (Starlink: Battle for Atlas; the reader
after nxnative's, MIT). Synthetic slices only."""
import contextlib
import io
import os
import random
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lz4.block
from test_split_gzip import fz, ss
import snowlz4


def noise(n, seed): return random.Random(seed).randbytes(n)


def shader(stage, n, seed):
    ctl, code = stage; code += noise(n, seed)
    return ctl[:0x704] + struct.pack('<I', len(code)) + ctl[0x708:], code


def cache(*stages):
    body = b''.join(c + k for c, k in stages)
    return snowlz4.HEADER.pack(snowlz4.MAGIC, 0x65, 0, len(body), 0) + body


def pack(raw): return b''.join(lz4.block.compress(raw[i:i + 0x10000], store_size=False) for i in range(0, len(raw), 0x10000))


A, B, BIG = shader(fz.VS, 0x200, 1), shader(fz.PS, 0x400, 2), shader(fz.PS, 0x24000, 3)
SLICE = snowlz4.SLICE + noise(100, 4) + pack(cache(A, B)) + noise(50, 5) + pack(cache(BIG)) + pack(cache(B)) + noise(40, 6)
WANT = {ss.skey(*s) for s in (A, B, BIG)}


class SnowLz4(unittest.TestCase):
    def scan(self, d):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()) as log:
            p = Path(tmp) / 'sdf-B-1000.sdfdata'; p.write_bytes(d)
            res = ss.scan_file((str(p), 'onward/' + p.name))
        return res, log.getvalue()

    def test_cache_files_of_one_and_several_blocks(self):
        (_, keys, pairs, extra), log = self.scan(SLICE)
        self.assertEqual((set(keys), pairs, extra, log), (WANT, set(), {}, ''))
        self.assertEqual(keys[ss.skey(*A)][0], f'/onward/sdf-B-1000.sdfdata#SNOWDROP@{len(snowlz4.SLICE) + 100:#x}:0x14')

    def test_block_end_is_the_encoders(self):
        for raw in (bytes(70), noise(70, 7), b'ab' * 30000, cache(A, B), noise(300, 8) + bytes(5000) + noise(20, 9)):
            z = lz4.block.compress(raw, store_size=False)
            self.assertEqual(snowlz4.block_end(z + noise(64, 10), len(raw)), len(z))
            self.assertEqual(snowlz4.prefix(z, len(raw)), raw)
            self.assertEqual(snowlz4.prefix(z, 20), raw[:20])

    def test_a_block_the_library_refuses(self):
        """The Python decoder reads it: the library is stricter about how a block ends"""
        with mock.patch.object(lz4.block, 'decompress', side_effect=lz4.block.LZ4BlockError): self.assertEqual(snowlz4.cache(pack(cache(A)), 0, len(cache(A))), (cache(A), len(pack(cache(A)))))

    def test_only_version_23(self):
        for v in (22, 24): self.assertEqual(self.scan(b'BERG' + struct.pack('<I', v) + SLICE[8:]), (('onward/sdf-B-1000.sdfdata', {}, set(), {}), ''))

    def test_the_other_records_are_found_as_before(self):
        rec = struct.pack('<5I', 0xabcd00c5, 0, 0, len(cache(A)) - 20, 0); import zlib
        z = zlib.compress(cache(A)[20:]); d = b'BERG\x17\0\0\0' + rec[:16] + struct.pack('<I', len(z)) + z
        (_, keys, _, extra), log = self.scan(d)
        self.assertEqual(({k: v[0] for k, v in keys.items()}, extra, log), ({ss.skey(*A): '/onward/sdf-B-1000.sdfdata#SNOWDROP@0x8:0x0'}, {}, ''))

    def test_stray_magics_are_passed_over(self):
        d = snowlz4.SLICE + b'\x40' + snowlz4.MAGIC + b'\xf0' + snowlz4.MAGIC * 5 + b'\x60' + snowlz4.MAGIC + noise(200, 11) + pack(cache(A)) + b'\x90' + snowlz4.MAGIC
        (_, keys, _, extra), log = self.scan(d)
        self.assertEqual((set(keys), extra, log), ({ss.skey(*A)}, {}, ''))

    def test_a_damaged_cache_file_is_said_and_the_others_are_kept(self):
        big = pack(cache(BIG))
        for what, d in (('cut', snowlz4.SLICE + pack(cache(A)) + big[:-0x9000]), ('length', snowlz4.SLICE + pack(cache(A)) + pack(snowlz4.HEADER.pack(snowlz4.MAGIC, 1, 0, 0xffffff00, 0) + A[0]))):
            with self.subTest(what):
                (_, keys, _, extra), log = self.scan(d)
                self.assertEqual((set(keys), extra), ({ss.skey(*A)}, {})); self.assertRegex(log, r'^\[RED\] .*left out\n$')


if __name__ == '__main__': unittest.main()
