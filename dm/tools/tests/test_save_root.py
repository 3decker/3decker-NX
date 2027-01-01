"""What a game deletes of its save, in dm/host: the root of the mount stays ("save:/" deleted with all in it was the end of saving until the next start), nothing is lost before the
Commit, neither a delete that fails in the middle nor a file the storage failed to make reaches the committed save, an Unmount never keeps an emptied save for a later Commit, and a
stop or a full storage at any single change to the disk leaves the old save or the new one, whole. The host's own code, built for this computer
(dm/tools/tests/save_root_harness.py, with the tests)."""
import os
import shutil
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from save_root_harness import OtherVersionTests, SaveRootTests, TraceTests


@unittest.skipUnless(shutil.which('cc') and sys.platform != 'darwin', 'no C compiler, or a Mac (renamex_np in place of the journal)')
class SaveRoot(TraceTests, SaveRootTests, unittest.TestCase):
    HOST = Path(__file__).resolve().parents[2] / 'host'

    def test_a_commit_syncs_only_what_it_changed(self):
        """The game waits for each fsync. With 31 folders and three files changed in three of them: 3 files, 3 folders of the copy, the marker, 3 folders of the save and twice the folder
        beside it. No change: nothing is synced, and nothing in the save is touched"""
        n = lambda t: sum(w == 'sync' for w, _ in t)
        self.assertEqual(n(self.trace('edit', 'folders')), 12); self.assertEqual(n(self.trace('edit')), 12)
        for make in ('make', 'folders'):
            t = self.trace('same', make); self.assertEqual(n(t), 0); self.assertFalse([p for _, p in t if not p.startswith('save.new')], t)


OLD_HOST = os.environ.get('DM_OLD_HOST_S1')   # the dm/host folder of an earlier version (a checkout of its tag)


@unittest.skipUnless(OLD_HOST and SaveRoot.HOST.is_dir() and shutil.which('cc') and sys.platform != 'darwin', 'DM_OLD_HOST_S1 names no earlier version')
class OtherVersion(OtherVersionTests, SaveRoot):
    OLD = OLD_HOST


if __name__ == '__main__':
    unittest.main()
