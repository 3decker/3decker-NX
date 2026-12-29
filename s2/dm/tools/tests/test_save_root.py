"""What a game deletes of its save, in s2/dm/host: the root of the mount stays ("save:/" deleted with all in it was the end of saving until the next start), nothing is lost before the
Commit, neither a delete that fails in the middle nor a file the storage failed to make reaches the committed save, an Unmount never keeps an emptied save for a later Commit, and a
stop or a full storage at any single change to the disk leaves the old save or the new one, whole. The host's own code, built for this computer
(dm/tools/tests/save_root_harness.py, with the tests)."""
import os
import shutil
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / 'dm/tools/tests'))
from save_root_harness import OtherVersionTests, SaveRootTests


@unittest.skipUnless(shutil.which('cc') and sys.platform != 'darwin', 'no C compiler, or a Mac (renamex_np in place of the journal)')
class SaveRoot(SaveRootTests, unittest.TestCase):
    HOST = Path(__file__).resolve().parents[2] / 'host'
    REFUSED = {1, 2}   # a failed copy or swap is answered to the game only; the player's notice comes with a failed write

    def test_a_delete_the_storage_refused_is_not_committed_as_done(self): self.own('deletes')


OLD_HOST = os.environ.get('DM_OLD_HOST')   # the s2/dm/host folder of an earlier version (a checkout of its tag)


@unittest.skipUnless(OLD_HOST and SaveRoot.HOST.is_dir() and shutil.which('cc') and sys.platform != 'darwin', 'DM_OLD_HOST names no earlier version')
class OtherVersion(OtherVersionTests, SaveRoot):
    OLD = OLD_HOST


if __name__ == '__main__':
    unittest.main()
