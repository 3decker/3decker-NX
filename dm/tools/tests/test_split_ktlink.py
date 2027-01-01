"""Koei Tecmo's LINKDATA archives with their index inside (ssr_ktlink.py): A.O.T. 2: Final Battle. Synthetic data only, no game files."""
import contextlib
import io
import struct
import tempfile
import unittest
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

    def file(self, d):
        t = tempfile.NamedTemporaryFile(delete=False); self.addCleanup(Path(t.name).unlink); t.write(d); t.close(); return t.name


if __name__ == '__main__': unittest.main()
