"""Koei Tecmo's LINKDATA archives with their index inside (ssr_ktlink.py): A.O.T. 2: Final Battle. Synthetic data only, no game files."""
import contextlib
import io
import struct
import tempfile
import unittest
import unittest.mock
import zlib
from pathlib import Path

from test_split_gzip import fz, ss
import shader_readers
import ssr_ktlink as kl

NAME = 'Linkdata/LINKDATA_A.BIN'


def packed(d, step=300):
    out = struct.pack('<I', len(d))
    for i in range(0, len(d), step): z = zlib.compress(d[i:i + step], 9); out += struct.pack('<I', len(z)) + z
    return out + bytes(4)


def archive(entries, align=256):
    """entries: [(stored bytes, inflated length or 0)]"""
    at = (16 + 16 * len(entries) + align - 1) // align; idx, body = b'', b''
    for d, size in entries:
        idx += struct.pack('<4I', at + len(body) // align, 0, len(d), size); body += d + bytes(-len(d) % align)
    return (struct.pack('<4I', 0x77DF9, len(entries), align, 0) + idx).ljust(at * align, b'\0') + body


def scan(data):
    with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()) as said:
        p = Path(tmp, 'a.bin'); p.write_bytes(data); found = ss.Shaders()
        res = shader_readers.scan(ss, str(p), NAME, data[:16], (str(p), NAME), found, {})
    return res, sorted((e[0], *e[1:]) for e in res[1].values()) if res else None, said.getvalue()


class KtLink(unittest.TestCase):
    def setUp(self):
        self.vs, self.ps = fz.glslc([fz.VS]), fz.glslc([fz.PS])
        self.v, = [r[1:] for r in ss.glslc_shaders(self.vs, 'x')]; self.p, = [r[1:] for r in ss.glslc_shaders(self.ps, 'x')]

    def test_stored_and_compressed_entries(self):
        d = b'map' * 200 + self.ps
        res, rows, said = scan(archive([(b'', 0), (self.vs, 0), (packed(d), len(d))]))
        self.assertEqual([tuple(r[:len(self.v) + 1]) for r in rows], [(f'/{NAME}#1#GLSLC@0x0', *self.v), (f'/{NAME}#2#GLSLC@{600:#x}', *self.p)]); self.assertEqual(said, '')

    def test_an_entry_in_another_form_is_read_as_stored(self):
        cut = packed(self.ps)[:-40]
        res, rows, said = scan(archive([(cut, len(self.ps)), (self.vs, len(self.vs) + 1), (packed(self.ps), len(self.ps))]))
        self.assertEqual([r[0] for r in rows], [f'/{NAME}#1#GLSLC@0x0', f'/{NAME}#2#GLSLC@0x0']); self.assertIn('2 compressed entries of 3', said)

    def test_a_placeholder_is_no_unknown_form(self):
        res, rows, said = scan(archive([(b'\1\1\1\1', 64), (self.vs, 0)]))
        self.assertEqual([r[0] for r in rows], [f'/{NAME}#1#GLSLC@0x0']); self.assertEqual(said, '')

    def test_lengths_that_lie(self):
        d = packed(self.ps)
        for what, bad, n in (('long', d, len(self.ps) + 1), ('short', d, len(self.ps) - 1), ('no end', d[:10], len(self.ps)), ('empty', b'', 5), ('bomb', struct.pack('<2I', 10, 64) + zlib.compress(bytes(50000)).ljust(64, b'\0'), 10)):
            with self.subTest(what): self.assertIsNone(kl.inflated(bad, n))

    def test_another_file_with_the_same_first_word_is_read_whole(self):
        d = bytearray(archive([(self.vs, 0)]))
        self.assertTrue(kl.takes(ss, '', NAME, bytes(d[:16]), ()))
        for at, v in ((4, 0), (8, 3), (12, 1)):
            e = d[:]; struct.pack_into('<I', e, at, v); self.assertFalse(kl.takes(ss, '', NAME, bytes(e[:16]), ()), at)
        for at, v in ((4, 1 << 20), (16, 1 << 20), (20, 1)):   # an index or an entry past the end
            e = d[:]; struct.pack_into('<I', e, at, v); self.assertIsNone(kl.scan(ss, self.file(e), NAME, bytes(e[:16]), (), [], {}), at)

    def test_never_fewer_than_the_whole_file(self):
        """What the reading of the whole file finds is found too: each archive is read both ways"""
        cut = len(self.vs) // 2; gap = archive([(self.vs, 0), (b'x' * 700, 0)])
        bad = b'SARC' + b'\x14\0\xff\xfe' + b'\xff' * 40
        bnsh = b'BNSH' + bytes(4) + b'\xff' * 0x100
        split = archive([(self.vs[:cut], 0), (self.vs[cut:], 0)], align=16)   # one output over two entries
        cases = {'a damaged SARC': archive([(self.vs, 0), (bad, 0), (self.ps, 0)]), 'a damaged BNSH': archive([(self.vs, 0), (bnsh, 0), (self.ps, 0)]),
                 'after the last entry': gap + self.ps, 'before the first': self.before(), 'over two entries': split,
                 'in the bytes of a compressed one': archive([(packed(b'a' * 50) + self.ps, 50), (self.vs, 0)]), 'in one that does not inflate': archive([(bytes(20) + self.ps, 99), (self.vs, 0)])}
        for what, d in cases.items():
            with self.subTest(what):
                res, rows, _ = scan(d); old = ss.Shaders()
                with contextlib.redirect_stdout(io.StringIO()): ss.scan_whole(self.file(d), NAME, d[:16], old, {})
                self.assertTrue(old.uniq); self.assertLessEqual(old.uniq.keys(), res[1].keys())
        self.assertEqual([r[0] for r in scan(cases['after the last entry'])[1]], [f'/{NAME}#0#GLSLC@0x0', f'/{NAME}#GLSLC@{len(gap):#x}'])

    def before(self):
        d = bytearray(archive([(self.vs, 0)], align=16)); n = -len(self.ps) % 16 + len(self.ps); at = struct.unpack_from('<I', d, 16)[0]
        struct.pack_into('<I', d, 16, at + n // 16); return bytes(d[:at * 16] + self.ps.ljust(n, b'\0') + d[at * 16:])

    def test_a_damaged_entry_keeps_the_compressed_ones(self):
        bad = b'SARC' + b'\x14\0\xff\xfe' + b'\xff' * 40; d = packed(self.ps)
        res, rows, said = scan(archive([(self.vs, 0), (bad, 0), (d, len(self.ps))]))
        self.assertEqual([r[0] for r in rows], [f'/{NAME}#0#GLSLC@0x0', f'/{NAME}#2#GLSLC@0x0']); self.assertIn('read whole too (entry 1', said)

    def test_an_entry_over_the_limit_is_not_inflated(self):
        big = struct.pack('<I', kl.ENTRY_MAX + 1) + struct.pack('<I', 8) + bytes(8)
        with unittest.mock.patch.object(kl.zlib, 'decompressobj', side_effect=AssertionError): self.assertIsNone(kl.inflated(big, kl.ENTRY_MAX + 1))
        res, rows, said = scan(archive([(big, kl.ENTRY_MAX + 1), (self.vs, 0)]))
        self.assertEqual([r[0] for r in rows], [f'/{NAME}#1#GLSLC@0x0']); self.assertIn('1 compressed entries of 2', said)

    def test_entries_over_the_same_bytes_end(self):
        """Entries that differ only in their lengths, over one place: the limit stops them, and the whole file is read"""
        d = bytearray(archive([(self.vs + bytes(4000), 0)] * 40)); at = struct.unpack_from('<I', d, 16)[0]
        for i in range(40): struct.pack_into('<4I', d, 16 + 16 * i, at, 0, len(self.vs) + i, 0)
        with unittest.mock.patch.object(kl, 'ENTRY_MAX', 0), unittest.mock.patch.object(kl, 'TOTAL_TIMES', 0.05), unittest.mock.patch.object(kl.Archive, 'entry', autospec=True, side_effect=kl.Archive.entry) as one:
            res, rows, said = scan(bytes(d))
        self.assertLess(one.call_count, 40); self.assertEqual(len(rows), 1); self.assertIn('add up to more than', said)

    def file(self, d):
        t = tempfile.NamedTemporaryFile(delete=False); self.addCleanup(Path(t.name).unlink); t.write(d); t.close(); return t.name


if __name__ == '__main__': unittest.main()
