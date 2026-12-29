"""A large mapped file is searched in windows that go back to the system (Red Dead Redemption, 2026-12-24: a 6 GB archive stayed in the process whole, and Android ended the
preparation for lack of memory). The searches find what re and find do, at every place around a window's end, and every page is given back. No game files."""
import mmap, random, re, tempfile, unittest
from unittest import mock

from dm.tools.tests.test_split_targeted import ss as split
import romfs


class Windows(unittest.TestCase):
    def setUp(self):
        self.window = 4 * mmap.PAGESIZE
        for name, v in (('LARGE_FILE', self.window), ('SCAN_WINDOW', self.window)):
            p = mock.patch.object(split, name, v); p.start(); self.addCleanup(p.stop)
        rnd = random.Random(7); data = bytearray(rnd.choices(b'ab', k=9 * self.window + 123))
        for b in range(self.window, len(data), self.window):
            at = b - rnd.randrange(0, 8); data[at:at + 8] = b'BNSH\0\0\0\0'
        self.data = bytes(data)
        self.f = tempfile.TemporaryFile(); self.addCleanup(self.f.close)
        self.f.write(b'x' * 100 + self.data); self.f.flush()

    def maps(self):
        yield romfs._Map(self.f.fileno(), 100, len(self.data))   # a file inside a .nup, not at a page's start
        g = tempfile.TemporaryFile(); self.addCleanup(g.close); g.write(self.data); g.flush()
        yield romfs.mapped_bytes(g)

    def test_finds_the_same(self):
        for d in self.maps():
            for rx in (re.escape(b'BNSH\0\0\0\0'), b'aaaa', re.compile(b'b[ab]b'), b'nowhere'):
                self.assertEqual([m.span() for m in split.finditer(rx, d)], [m.span() for m in re.finditer(rx, self.data)])
            self.assertTrue(split.holds(d, b'BNSH\0\0\0\0')); self.assertFalse(split.holds(d, b'nowhere'))
            self.assertTrue(split.holds(d, self.data[self.window - 3:self.window + 20]))   # over a window's end

    @unittest.skipUnless(hasattr(mmap.mmap, 'madvise'), 'this system has no madvise: the search leaves the pages to it')
    def test_gives_every_page_back(self):
        for d in self.maps():
            gone, real = [], getattr(d, 'mapping', d)
            class Map:
                def madvise(self, how, start, n, real=real, gone=gone): real.madvise(how, start, n); gone.append((how, start, start + n))
            class View:
                mapping, delta = Map(), getattr(d, 'delta', 0)
                def __len__(self, d=d): return len(d)
            last = None
            for a, b in split.search_windows(View()):
                self.assertLessEqual(b - a, self.window)
                if last is not None: self.assertGreaterEqual(gone[-1][2], View.delta + last)   # the one before is gone when the next is read
                last = b
            self.assertEqual({h for h, _, _ in gone}, {mmap.MADV_DONTNEED})
            self.assertEqual((gone[0][1], gone[-1][2]), (0, View.delta + len(d)))
            self.assertTrue(all(x[2] >= y[1] for x, y in zip(gone, gone[1:])))


if __name__ == '__main__': unittest.main()
