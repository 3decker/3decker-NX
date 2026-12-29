"""No reader of the shader scan holds a large file in memory (Red Dead Redemption, 2026-12-24: its 6 GB archive did, and Android ended the preparation). Every file type scan_open
tells by its first bytes gets a large empty file; the types are read from its source, so a new reader is tried too. No game files."""
import contextlib, inspect, io, os, re, tempfile, tracemalloc, unittest
from unittest import mock

from dm.tools.tests.test_split_targeted import ss as split

SIZE, MOST = 64 << 20, 16 << 20
MAGICS = {}
for _n, _what in re.findall(r"head\[:(\d+)\] == ([A-Z_0-9]+|b'[^']+')", inspect.getsource(split.scan_open)):
    MAGICS.setdefault(eval(_what, vars(split)) if _what[0] == 'b' else getattr(split, _what), _what)


class LargeFiles(unittest.TestCase):
    def peak(self, magic, name):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, name)
            with open(path, 'wb') as f: f.write(magic); f.truncate(SIZE)   # no disk space: the rest is a hole
            with mock.patch.object(split, 'LARGE_FILE', 1 << 20), mock.patch.object(split, 'SCAN_WINDOW', 1 << 20), contextlib.redirect_stdout(io.StringIO()):
                tracemalloc.start()
                try: split.scan_file((path, name)); return tracemalloc.get_traced_memory()[1]
                finally: tracemalloc.stop()

    def test_none_is_read_whole(self):
        self.assertGreater(len(MAGICS), 15)
        for magic, what in MAGICS.items():
            if magic in (split.ZSTD_MAGIC, split.NLG_DICT): continue   # one compressed stream; a small index beside its data files
            with self.subTest(what): self.assertLess(self.peak(magic, 'big.bin'), MOST)
        with self.subTest('unknown'): self.assertLess(self.peak(b'\1\2\3\4', 'big.bin'), MOST)
        with self.subTest('chunked zlib'): self.assertLess(self.peak(b'\0\0\1\0', 'big.gz'), MOST)

    def test_same_bytes_either_way(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, 'f'); data = os.urandom(5000)
            with open(path, 'wb') as f: f.write(data)
            for large in 1 << 20, 100:
                with mock.patch.object(split, 'LARGE_FILE', large): b = split.whole(path)
                self.assertEqual((b[:], len(b), b[4999], b.find(data[4000:4010])), (data, 5000, data[4999], data.find(data[4000:4010])))
                b = None   # (Windows does not delete a mapped file)


if __name__ == '__main__': unittest.main()
