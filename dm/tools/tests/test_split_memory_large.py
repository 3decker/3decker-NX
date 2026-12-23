"""shader_split's memory with a very large shader set. Metroid Prime 4: Beyond has 259,989 shaders, over 2 GB of control sections and code areas, 1.3 GB of them in one pack:
the split kept them all, pickled each flush in memory and read it back, and phones of 8 and 12 GB had no memory left. A pack is now several jobs (rfrm_jobs), a flush is
pickled into its file, and the shaders' code waits in a temporary file (CodeStore). Synthetic packs only (retro_pak_fixture.py)."""
import contextlib
import hashlib
import io
import os
import pickle
import shutil
import sys
import tempfile
import tracemalloc
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / 'gfx/tools')]
import retro_pak_fixture as R  # noqa: E402
_had = os.environ.get('DM_GAME'); os.environ['DM_GAME'] = '010012101468C000'   # shader_split loads a profile at import
import shader_split as ss  # noqa: E402
if _had is None: del os.environ['DM_GAME']
else: os.environ['DM_GAME'] = _had

MiB = 1 << 20
SIZE, PER = 9600, 40   # a code area's bytes, the programs of a resource: about 1 MB of shaders each


def digest(p):   # not the bytes: the test measures memory
    with open(p, 'rb') as f: return hashlib.file_digest(f, 'sha256').hexdigest()


class LargeSet(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp()); cls.addClassCleanup(shutil.rmtree, cls.tmp)
        cls.rom = cls.tmp / 'romfs'; cls.rom.mkdir()
        cls.seeds = 0
        def pak(name, n):
            R.write_pak(cls.rom / name, [R.material(range(cls.seeds + i * PER, cls.seeds + (i + 1) * PER), SIZE) for i in range(n)]); cls.seeds += n * PER
        pak('a_big.pak', 100); pak('b.pak', 3); pak('c.pak', 3)
        (cls.rom / 'b_other.bin').write_bytes(b'no shaders')

    def split(self, name, J=1, cache=True, hold=8 * MiB):
        out = self.tmp / name
        shutil.rmtree(out, ignore_errors=True)
        files = [(str(p), p.name) for p in sorted(self.rom.iterdir())]
        env = {'PN_REUSE': '0', 'DM_GAME': '010012101468C000'}
        with mock.patch.dict(os.environ, env), contextlib.redirect_stdout(io.StringIO()) as said, \
             mock.patch.object(ss.CodeStore, 'HOLD', hold), mock.patch.object(ss.ScanCache, 'HOLD', 8 * MiB):
            big, todo = ss.scan_jobs(files)
            t = ss.split_tables([], big, todo, [], J, None, {}, ss.ScanCache(str(self.tmp / (name + '.scan')), 'D') if cache else None)
            ss.write_outputs(t, str(out / 'pkg'), *(str(out / n) for n in ('map.tsv', 'facts.tsv', 'pairs.tsv', 'pso.tsv')))
        self.said = said.getvalue()
        return {p.relative_to(out).as_posix(): digest(p) for p in sorted(out.rglob('*')) if p.is_file()}

    def whole(self):   # each pack one job, every shader in memory: the split as it was
        with mock.patch.object(ss, 'rfrm_jobs', lambda files, packs: files), mock.patch.object(ss, 'batch_cuts', lambda b: b):
            return self.split('whole', cache=False, hold=1 << 40)

    def test_same_bytes_in_a_bounded_peak(self):
        want = self.whole()
        self.assertEqual((self.tmp / 'whole/map.tsv').read_bytes().count(b'#SNVN@'), 2 * self.seeds)
        self.split('warm')   # the imports
        tracemalloc.start()
        try: got = self.split('bounded'); peak = tracemalloc.get_traced_memory()[1]
        finally: tracemalloc.stop()
        self.assertEqual(got, want)
        code = 2 * self.seeds * (SIZE + 0x880)
        self.assertGreater(code, 90 * MiB)
        self.assertLess(peak, 75 * MiB, f'{peak / MiB:.0f} MiB for {code / MiB:.0f} MiB of shaders: they are in memory together again')

    def test_workers_and_no_cache_give_the_same_bytes(self):
        want = self.whole()
        self.assertEqual(self.split('nocache', cache=False), want)
        self.assertEqual(self.split('workers', J=2), want)

    def test_a_stop_loses_only_the_batch_it_was_in(self):
        want, real, n = self.whole(), ss.scan_batch, []
        def stop(b):
            n.append(b)
            if len(n) == 4: raise KeyboardInterrupt
            return real(b)
        with mock.patch.object(ss, 'scan_batch', stop), self.assertRaises(KeyboardInterrupt): self.split('stop')
        n.clear()
        with mock.patch.object(ss, 'scan_batch', lambda b: n.append(b) or real(b)): self.assertEqual(self.split('stop'), want)
        self.assertIn('resuming the split: 3 file(s)', self.said)
        self.assertNotIn(self.rom / 'a_big.pak', [Path(j[0]) for b in n for j in b if len(j) > 2 and j[2][1] == 0])

    def test_a_large_pack_keeps_its_place_among_the_files(self):
        with contextlib.redirect_stdout(io.StringIO()): _, todo = ss.scan_jobs([(str(p), p.name) for p in sorted(self.rom.iterdir())])
        self.assertEqual([j[1] for j in todo], ['a_big.pak'] * 4 + ['b.pak', 'b_other.bin', 'c.pak'])
        self.assertEqual([j[2][1:3] for j in todo if len(j) > 2], [(0, 32), (32, 64), (64, 96), (96, 100)])

    def test_a_pack_read_by_slices(self):   # the pieces find reads overlap, and the reader takes a file with no descriptor
        Slices = ss.shader_readers.ssr_rfrm.Slices
        f = io.BytesIO(bytes((1 << 20) - 2) + b'ADIR' + bytes(9))
        d = Slices(f)
        self.assertEqual((d.find(b'ADIR', 0x20), d.find(b'nope'), d.find(b'ADIR', 1 << 20)), ((1 << 20) - 2, -1, -1))
        p = self.rom / 'c.pak'
        with open(p, 'rb') as g: got = list(ss.rfrm_shaders(Slices(g), '/c.pak'))
        self.assertEqual(got, list(ss.rfrm_shaders(p.read_bytes(), '/c.pak'))); self.assertEqual(len(got), 6 * PER)

    def test_a_compressed_pack_is_read_in_one_pass(self):   # a .nup's zstd file: no temporary copy, and its ranges do not start it over
        import nup
        z = R.zstd(); p = self.rom / 'a_big.pak'; packed = self.tmp / 'a_big.zst'; packed.write_bytes(z.compress(p.read_bytes(), level=1))
        streams, real_open, real_raw = [], open, nup._Raw
        def opened(f, *a, **k):
            return io.BufferedReader(nup._Zstd(str(packed), 0, packed.stat().st_size, p.stat().st_size)) if str(f) == str(p) else real_open(f, *a, **k)
        def raw(*a): streams.append(a); return real_raw(*a)
        jobs = [(str(p), 'a_big.pak')]
        def keys(js): return [k for j in js for k in ss.scan_file(j)[1]]
        want = keys(jobs)
        with mock.patch.object(ss, 'open', opened), mock.patch.object(nup, 'SMALL', 0), mock.patch.object(nup, '_Raw', raw), \
             mock.patch.object(nup._Zstd, 'fileno', side_effect=AssertionError('copied to a temporary file')):
            ranges = ss.rfrm_jobs(jobs, {str(p)}); planned = len(streams)
            self.assertEqual(len(ranges), 4)
            self.assertEqual(keys(ranges), want)
        self.assertEqual(len(streams) - planned, 4 + 1)   # each range's first bytes (scan_file_in), and one stream for all of them

    def test_no_room_for_the_temporary_file(self):   # one red line, the code stays in memory, the same package
        want = self.whole()
        with mock.patch('tempfile.TemporaryFile', side_effect=OSError(28, 'No space left on device')): got = self.split('full')
        self.assertEqual(got, want); self.assertEqual(self.said.count('[RED]'), 1); self.assertIn('No space left', self.said)

    def test_a_part_written_by_an_older_split_loads(self):   # one pickle in memory, plain bytes: what flush wrote before
        d = self.tmp / 'old'; d.mkdir(); (d / 'digest').write_text('D')
        r = ('x', {'k': ('/x', 'vs', b'c', b'k', (b's', None, True))}, {('a', 'b')}, {})
        (d / '0.pkl').write_bytes(pickle.dumps({0: r, 1: r}, pickle.HIGHEST_PROTOCOL))
        with contextlib.redirect_stdout(io.StringIO()): c = ss.ScanCache(str(d), 'D')
        self.assertEqual(c.cached(0, 2), [r, r])

    def test_a_file_that_found_no_memory_is_read_again(self):
        with contextlib.redirect_stdout(io.StringIO()):
            c = ss.ScanCache(str(self.tmp / 'mem'), 'D')
            c.add(0, [('x', {}, set(), ('unreadable', 'x: MemoryError: ')), ('y', {}, set(), ('unreadable', 'y: cut short'))]); c.flush()
        self.assertEqual((c.has_batch(0, 1), c.has_batch(1, 1)), (False, True))


if __name__ == '__main__': unittest.main()
