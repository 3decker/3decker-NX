"""A zstd extent has one decode budget and, when needed, one anonymous file across all its names and opens."""
import concurrent.futures
import errno
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_nup import have_zstd, nup, romfs, write_nup

BLOCK = 128 << 10
DATA = b''.join(bytes([i]) * BLOCK for i in range(8))


@unittest.skipUnless(have_zstd(), 'needs zstd')
class Readers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        root = Path(folder.name)
        rom = root / 'base/romfs'
        rom.mkdir(parents=True)
        for name, data in [('a', DATA), ('alias', DATA), ('a.pak', DATA), ('b', DATA[::-1]), ('c', b'C' * len(DATA)), ('d', b'D' * len(DATA))]:
            (rom / name).write_bytes(data)
        cls.path = str(write_nup(root, root / 'game.nup')) + ':base/romfs/'

    def setUp(self):
        self.temp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, DM_TEMP=str(self.temp)))
        self.enterContext(patch.object(nup, 'SMALL', 1))
        self.enterContext(patch.object(nup, 'REPLAY', BLOCK))
        self.enterContext(patch('shutil.disk_usage')).return_value.free = 1 << 40
        self.enterContext(patch.object(nup, 'HOLD', 0))
        self.enterContext(nup.held())   # as the phone's search runs

    def reader(self, name='a'):
        return romfs.open(self.path + name, 'rb', buffering=0)

    def test_forward_run_and_short_table_rewinds_need_no_copy(self):
        with self.reader() as f, patch.object(tempfile, 'TemporaryFile', wraps=tempfile.TemporaryFile) as make:
            for i in range(12):
                f.seek(0)
                self.assertEqual(f.read(16), DATA[:16])
            self.assertTrue(f.streamed())
            self.assertEqual(f.read(), DATA[16:])
            self.assertTrue(f.streamed())
            make.assert_not_called()

    @unittest.skipIf(os.name == 'nt', 'replaces a file that is open, which Windows does not allow')
    def test_replaced_mount_does_not_share_a_copy(self):
        # Keep one handle to the old inode open across the replacement.
        path = self.temp / 'mount.nup'
        for tag in ('A', 'B'):
            root = self.temp / tag
            (root / 'base/romfs').mkdir(parents=True)
            (root / 'base/romfs/a').write_bytes(tag.encode() * BLOCK)
            write_nup(root, root / 'new.nup').replace(path)
            f = self.enterContext(romfs.open(f'{path}:base/romfs/a', 'rb'))
            f.fileno()
            self.assertEqual(f.read(1), tag.encode())
            if tag == 'A': first = f
        self.assertEqual(first.read(1), b'A')

    def test_cost_includes_skips_and_reopens_but_not_cheap_probes(self):
        with patch.object(tempfile, 'TemporaryFile', wraps=tempfile.TemporaryFile) as make:
            with self.reader() as f:
                self.assertEqual(f.read(), DATA)
                f.seek(0)
                self.assertEqual(f.read(8), DATA[:8])
            with self.reader('alias') as f:
                self.assertTrue(f.streamed())
                self.assertEqual(f.read(16), DATA[:16])
                make.assert_not_called()
                f.seek(-16, 2)
                self.assertEqual(f.read(), DATA[-16:])
                self.assertFalse(f.streamed())
            with self.reader() as f:
                self.assertFalse(f.streamed())
                self.assertEqual(f.read(), DATA)
            self.assertEqual(make.call_count, 1)
            self.assertEqual(make.call_args.kwargs['dir'], str(self.temp))

    def test_independent_opens_and_mappings(self):
        with self.reader() as one, self.reader() as two:
            two.seek(BLOCK + 1)
            fd = one.fileno()
            self.assertFalse(two.streamed())
            fd2 = two.fileno()
            self.assertNotEqual(fd, fd2)
            self.assertTrue(os.path.samestat(os.fstat(fd), os.fstat(fd2)))
            with romfs.mmap.mmap(fd, 0, access=romfs.mmap.ACCESS_READ) as m:
                one.close()
                self.assertEqual(m[-16:], DATA[-16:])
                self.assertEqual(two.read(15), DATA[BLOCK + 1:BLOCK + 16])
                self.assertEqual(two.tell(), BLOCK + 16)
                with self.reader('alias') as three:
                    self.assertEqual(three.tell(), 0)
                    self.assertTrue(os.path.samestat(os.fstat(fd2), os.fstat(three.fileno())))
            self.assertNotIn(fd, romfs._fd_ranges)
        self.assertNotIn(fd2, romfs._fd_ranges)

    def test_room(self):
        with patch('shutil.disk_usage') as usage, patch.object(tempfile, 'TemporaryFile', wraps=tempfile.TemporaryFile) as make:
            usage.return_value.free = nup.STAGE_SPARE + len(DATA) - 1
            with self.reader() as f:
                for off in reversed(range(0, len(DATA), BLOCK)):
                    f.seek(off)
                    self.assertEqual(f.read(BLOCK), DATA[off:off + BLOCK])
                self.assertTrue(f.streamed())
                make.assert_not_called()
                f.fileno()   # a mapping needs the whole file: it takes the spare room too
            usage.return_value.free += 1
            with self.reader('b') as f: self.assertTrue(f.stage())
            self.assertEqual(make.call_count, 2)

    def test_a_pool_worker_shares_nothing(self):
        with patch.object(nup, 'share', False), self.reader() as a, self.reader() as b:
            self.assertFalse(a.stage())
            a.fileno()
            self.assertTrue(b.streamed())
            self.assertEqual(a.read(), b.read())

    def test_two_threads_only_one_copy(self):
        both = threading.Barrier(2, timeout=5)
        def read(i):
            with self.reader() as f:
                both.wait()
                f.seek(i * BLOCK)
                with romfs.mmap.mmap(f.fileno(), 0, access=romfs.mmap.ACCESS_READ) as m:
                    both.wait()
                    self.assertEqual(f.read(BLOCK), m[i * BLOCK:(i + 1) * BLOCK])
                    return m[i * BLOCK]
        with patch.object(tempfile, 'TemporaryFile', wraps=tempfile.TemporaryFile) as make, concurrent.futures.ThreadPoolExecutor(2) as pool:
            self.assertEqual(list(pool.map(read, (1, 5))), [1, 5])
            self.assertEqual(make.call_count, 1)

    def test_out_of_space_mid_copy(self):
        temp = tempfile.TemporaryFile()
        with self.reader() as f, patch.object(tempfile, 'TemporaryFile', return_value=temp) as make, \
             patch.object(temp, 'write', side_effect=OSError(errno.ENOSPC, 'full')):
            self.assertEqual(f.read(), DATA)
            for off in (4 * BLOCK, 2 * BLOCK, BLOCK):
                f.seek(off)
                self.assertEqual(f.read(BLOCK), DATA[off:off + BLOCK])
            self.assertTrue(temp.closed)
            self.assertTrue(f.streamed())
            self.assertEqual(make.call_count, 1)

    def test_quota_is_no_space(self):
        with self.reader() as f, patch.object(tempfile, 'TemporaryFile', side_effect=OSError(errno.EDQUOT, 'quota')):
            self.assertFalse(f.stage())
            self.assertEqual(f.read(), DATA)

    def test_a_copy_in_the_spare_room_goes_at_close(self):
        with patch('shutil.disk_usage') as usage:
            for free, closed in ((nup.STAGE_SPARE - 1, True), (nup.STAGE_SPARE, False)):
                usage.return_value.free = free
                with self.reader() as f: f.fileno(); tmp = f.member.tmp
                self.assertEqual(tmp.closed, closed)

    def test_partial_copy_discarded_on_error(self):
        temp = tempfile.TemporaryFile()
        with self.reader() as f, patch.object(tempfile, 'TemporaryFile', return_value=temp), \
             patch.object(temp, 'write', side_effect=OSError(errno.EIO, 'write failed')):
            with self.assertRaisesRegex(OSError, 'write failed'): f.fileno()
            self.assertTrue(temp.closed)
            self.assertTrue(f.streamed())
        with self.reader() as f:
            f.fileno()
            self.assertEqual(f.read(), DATA)

    def test_copy_goes_when_the_search_ends(self):
        with patch.object(nup, '_held', None):
            with self.assertRaisesRegex(ValueError, 'search failed'), nup.held(), self.reader() as f:
                f.fileno()
                tmp = f.member.tmp
                f.close()
                self.assertFalse(tmp.closed)   # still there for the next open
                raise ValueError('search failed')
            self.assertTrue(tmp.closed)
            with self.reader() as f:
                f.fileno()
                tmp = f.member.tmp
            self.assertTrue(tmp.closed)

    def test_copies_do_not_pile_up(self):
        with self.reader('b') as kept, patch('shutil.disk_usage') as usage:
            usage.return_value.free = 1 << 40
            kept.stage()
            idle = []
            for name in ('a', 'c'):
                with self.reader(name) as f: f.stage(); idle.append(f.member.tmp)
            self.assertEqual([t.closed for t in idle], [False, False])
            with self.reader('a.pak') as f:   # a's own bytes stored once: the same copy
                self.assertFalse(f.streamed())
            usage.return_value.free = 0
            self.enterContext(self.reader('d')).stage()
            self.assertEqual([t.closed for t in idle], [True, True])   # no room: every copy nobody reads goes
            self.assertEqual(kept.read(3), DATA[-3:][::-1])


if __name__ == '__main__': unittest.main()
