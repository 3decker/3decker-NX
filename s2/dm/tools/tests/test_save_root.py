"""What a game deletes of its save, in s2/dm/host: the root of the mount stays ("save:/" deleted with all in it was the end of saving until the next start), nothing is lost before the
Commit, a delete that fails in the middle never reaches the committed save, and a stop before any single change to the disk leaves the old save or the new one, whole. The
host's own code, built for this computer (dm/tools/tests/save_root_harness.py)."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / 'dm/tools/tests'))
from save_root_harness import build
HOST = Path(__file__).resolve().parents[2] / 'host'
OLD, NEW, NONE = 10, 11, 12   # what the next start finds; 13 is a mix, 14 a save it cannot write, 15 a save that cannot be written again


@unittest.skipUnless(shutil.which('cc') and sys.platform != 'darwin', 'no C compiler, or a Mac (renamex_np in place of the journal)')
class SaveRoot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(); cls.d = Path(cls.tmp.name); cls.exe = build(HOST, cls.d)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_(self, *a):
        return subprocess.run([self.exe, *map(str, a)], capture_output=True, text=True, encoding='utf-8', errors='replace')

    def test_deleted_written_committed_and_mounted_again(self):
        r = self.run_('all', self.d / 'all'); self.assertEqual(r.returncode, 0, r.stderr)

    def stops(self, what):
        def one(n):
            s = self.d / f'{what}{n}' / 'save'; s.parent.mkdir()
            self.assertEqual(self.run_('make', s).returncode, 0)
            stopped = self.run_(what, s, n).returncode == 77
            return stopped, self.run_('look', s).returncode
        with ThreadPoolExecutor(8) as p: found = list(p.map(one, range(1, 32)))
        self.assertTrue(found[0][0] and not found[-1][0], 'the stops cover the whole run')
        return [x for stopped, x in found if stopped], found[-1][1]

    def test_a_stop_anywhere_leaves_the_old_save_or_the_new_one(self):
        for what, last in (('afresh', NEW), ('erase', NONE)):
            with self.subTest(what):
                seen, end = self.stops(what)
                self.assertEqual(end, last)
                self.assertEqual(set(seen), {OLD, last}, seen)
                self.assertEqual(seen, sorted(seen), 'once new, never old again')


if __name__ == '__main__':
    unittest.main()
