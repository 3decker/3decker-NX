"""3DECKER-NX: NXCX texture archives looked through in pieces give what the whole-file scan gives (TSUKIHIME A piece of blue glass moon's .mrg files), after nxnative's
test_split_nxcx.py (MIT). Synthetic bytes only."""
import random
import struct
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from test_split_gzip import fz, ss
import shader_readers
import ssr_nxcx

READER = next(r for r in shader_readers.READERS if r.module is ssr_nxcx)   # the registry's: it holds the module's functions

HEAD = b'NXCX' + bytes(12)
G = fz.glslc([fz.VS, fz.PS])


class Nxcx(unittest.TestCase):
    def both(self, d, piece=ssr_nxcx.PIECE):
        """(this reader's own answer, None when it gives the file back; the split's; the whole-file scan's)"""
        own = []
        def scan(*a, real=ssr_nxcx.scan): own.append(real(*a)); return own[-1]
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'a.mrg'; p.write_bytes(d); job = (str(p), 'data/a.mrg')
            with mock.patch.object(ssr_nxcx, 'PIECE', piece), mock.patch.object(READER, 'scan', scan): got = ss.scan_file(job)
            with mock.patch.object(READER, 'own_takes', return_value=False): want = ss.scan_file(job)
        self.assertEqual(got, want)
        return (own[0] if own else 'not taken'), got

    def test_textures_only(self):
        own, got = self.both(HEAD + random.Random(1).randbytes(300000), piece=4096)
        self.assertEqual(own, ('data/a.mrg', {}, set(), {}))

    def test_a_glslc_across_pieces(self):
        for cut in range(5):
            with self.subTest(cut=cut):
                own, got = self.both(HEAD + bytes(8192 - 16 - cut) + G + bytes(5000), piece=4096)
                self.assertIsNotNone(own); self.assertEqual(set(got[1]), {ss.skey(*fz.VS), ss.skey(*fz.PS)})

    def test_magics_by_chance(self):
        for what, d in (('glslc', b'\x91\x68\x86\x19'), ('control', bytes(4) + ss.CTL_MAGIC), ('code', ss.GFX_MAGIC), ('control and code', ss.CTL_MAGIC + b'\xff' * 0x900 + ss.GFX_MAGIC)):
            with self.subTest(what): self.assertEqual(self.both(HEAD + d + b'\xff' * 9000, piece=4096)[0], ('data/a.mrg', {}, set(), {}))

    def test_containers_go_to_the_whole_scan(self):
        for m in ssr_nxcx.containers(ss):
            for at in (0, 4096 - 16 - 1, 4096 - 16 - len(m) + 1):
                with self.subTest(m=m, at=at): self.assertIsNone(self.both(HEAD + bytes(at) + m + bytes(300), piece=4096)[0])
        own, _ = self.both(HEAD + fz.VS[0] + fz.VS[1] + bytes(64), piece=4096)   # a bare control section with its code area
        self.assertIsNone(own)

    def test_the_memory_is_a_piece(self):
        """No read is larger than a piece"""
        sizes = []
        class File:
            def __init__(self, f): self.f = f
            def seek(self, *a): return self.f.seek(*a)
            def read(self, n): sizes.append(n); return self.f.read(n)
        import io
        self.assertEqual(ssr_nxcx.look(ss, File(io.BytesIO(HEAD + bytes(100000))), 100016), (False, False, [], False))
        self.assertEqual(set(sizes), {ssr_nxcx.PIECE})

    def test_other_files_are_read_as_before(self):
        for d in (b'NXCY' + bytes(12) + G, HEAD[:4] + struct.pack('<3I', 0, 0, 1) + G):
            self.assertEqual(self.both(d)[0], 'not taken')


if __name__ == '__main__': unittest.main()
