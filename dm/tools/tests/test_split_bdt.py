"""The shader split of dvdbnd archives (Dark Souls Remastered; report #724: Android ended the build for memory three times in this step). An entry is read and inflated a piece at a
time, and the targeted scan reads only the entries the profile's map names. Synthetic archives only (dvdbnd_fixture.py)."""
import contextlib
import io
import os
import random
import shutil
import struct
import sys
import tempfile
import tracemalloc
import unittest
import zlib
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / 'gfx/tools')]
import dvdbnd_fixture as F  # noqa: E402
_had = os.environ.get('DM_GAME'); os.environ['DM_GAME'] = '01004AB00A260000'   # shader_split loads a profile at import
import shader_split as ss  # noqa: E402
if _had is None: del os.environ['DM_GAME']
else: os.environ['DM_GAME'] = _had

MiB = 1 << 20
TABLES = ('map', 'facts', 'pairs', 'pso', 'files')


def whole(path, rel, ents, out):   # the reader as it was: every entry inflated whole
    d = Path(path).read_bytes()
    for h, off, n in ents:
        label = f'/{rel}#{h:08x}'; b = d[off:off + n]
        if b[:4] == ss.DCX: b = zlib.decompress(b[0x4c:])
        if b[:4] != ss.BND3 or F.GLSLC not in b: continue
        for nm, x in ss.bnd3_members(b, label):
            if x[:4] == F.GLSLC: out.extend(ss.glslc_shaders(x, f'{label}/{nm}'))


class Bdt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp()); cls.addClassCleanup(shutil.rmtree, cls.tmp)
        r = random.Random(7); n = iter(range(1, 1 << 20))
        def shaders(count, size=9600): return F.bnd3([(f'N:\\FRPG\\Source\\Shader\\s{i}.{"vpo" if i % 5 == 0 else "fpo"}', F.output(i, 'vs' if i % 5 == 0 else 'ps', size)) for i in (next(n) for _ in range(count))])
        cls.archives = [shaders(30), shaders(7), shaders(3)]
        big = r.randbytes(MiB) * 96   # a large texture archive of the format that is not read, and a large file that is no archive
        cls.entries = [(0x10, F.dcx(big)), (0x31812108, F.dcx(cls.archives[0])), (0x20, F.dcx(F.bnd3([('N:/a.tpf', big)], 0x78))), (0x30, b'loose' * 1000), (0x8ea7bd18, F.dcx(cls.archives[1])),
                       (0x402a8196, cls.archives[2]), (0x50, F.dcx(F.bnd3([('N:/copy.fpo', F.output(1))]))), (0x40, b''), (0x60, b'BN')]
        cls.path = cls.tmp / 'dvdbnd0.bdt'; F.write(cls.path, cls.entries); cls.files = [(str(cls.path), 'dvdbnd0.bdt')]

    def split(self, want=None, sources=()):
        with contextlib.redirect_stdout(io.StringIO()) as said, mock.patch.dict(os.environ, PN_REUSE='0'), \
             mock.patch.object(ss, 'map_sources', lambda keys=False: set(sources)):
            self.jobs, todo = ss.scan_jobs(self.files, want)
            t = ss.split_tables([], self.jobs, todo, [], 1, None, {}, None)
        self.said = said.getvalue(); self.assertEqual(t['bad'], [])
        return {k: t[k] for k in TABLES} | {'keys': {k: v[:4] for k, v in t['keys'].items()}}

    def old(self):
        with mock.patch.object(ss, 'bdt_shaders', whole): return self.split()

    def test_the_same_shaders(self):
        want = self.old(); self.assertEqual(len(want['keys']), 40)
        self.assertEqual(self.split(), want)
        with mock.patch.object(ss, 'BDT_HOLD', 1000), mock.patch.object(ss, 'BDT_PIECE', 777): self.assertEqual(self.split(), want)   # inflated twice, the magic across two pieces

    def test_bounded_peak(self):   # the largest entry is 96 MiB and none of it is a shader
        def peak(reader):
            with mock.patch.object(ss, 'bdt_shaders', reader):
                tracemalloc.start()
                try: self.split(); return tracemalloc.get_traced_memory()[1]
                finally: tracemalloc.stop()
        self.split()
        self.assertGreater(peak(whole), 90 * MiB); self.assertLess(peak(ss.bdt_shaders), 12 * MiB)

    def test_targeted_reads_the_maps_entries_only(self):
        full = self.split(); src = [ln.split('\t')[4][1:] for ln in full['map'].splitlines()[3:]]
        self.assertTrue(all('#GLSLC@' in s for s in src))
        self.assertEqual(self.split({'dvdbnd0.bdt'}, src), full)
        self.assertEqual({e[0] for j in self.jobs for e in j[2]}, {0x31812108, 0x8ea7bd18, 0x402a8196})   # 0x50 holds a copy of a shader found before
        self.assertIn('targeted BDT: /dvdbnd0.bdt: 3 of 9 entries', self.said)

    def test_a_map_of_another_archive_reads_every_entry(self):
        self.assertEqual(self.split({'dvdbnd0.bdt'}, ['dvdbnd0.bdt#0badf00d/x.fpo#GLSLC@0x0', 'dvdbnd0.bdt#31812108/x.fpo#GLSLC@0x0']), self.split())
        with contextlib.redirect_stdout(io.StringIO()), mock.patch.object(ss, 'map_sources', lambda keys=False: {'dvdbnd0.bdt'}): self.assertEqual(ss.bdt_map_entries(self.files), {})

    def test_damaged_containers_are_said(self):
        good = F.dcx(self.archives[2])
        def scan(d):
            m = io.BytesIO(b'....' + d + b'next entry')
            return ss.bdt_archive(ss.shader_readers.ssr_rfrm.Slices(m), 4, len(d), '/x')
        self.assertEqual(scan(good), self.archives[2])
        n = struct.unpack_from('>I', good, 0x1c)[0]
        for size in (n - 1, n + 1):
            with self.assertRaises(SystemExit): scan(good[:0x1c] + struct.pack('>I', size) + good[0x20:])
        with self.assertRaises(zlib.error): scan(good[:-40])
        with self.assertRaises(SystemExit): scan(good.replace(b'DFLT', b'EDGE'))

    def test_a_compressed_nup_is_not_copied(self):   # its .bdt was written whole to a temporary file by each of up to 64 jobs
        import nup
        import retro_pak_fixture as R
        packed = self.tmp / 'bdt.zst'; packed.write_bytes(R.zstd().compress(self.path.read_bytes(), level=1)); size, real = self.path.stat().st_size, open
        def opened(f, *a, **k): return io.BufferedReader(nup._Zstd(str(packed), 0, packed.stat().st_size, size)) if str(f) == str(self.path) else real(f, *a, **k)
        want = self.split()
        with mock.patch.object(ss, 'open', opened), mock.patch.object(nup, 'SMALL', 0), mock.patch.object(nup._Zstd, 'fileno', side_effect=AssertionError('copied to a temporary file')):
            self.assertEqual(self.split(), want)


if __name__ == '__main__': unittest.main()
