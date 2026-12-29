"""What a game deletes of its save, in s2/dm/host: the root of the mount stays ("save:/" deleted with all in it was the end of saving until the next start), nothing is lost before the
Commit, neither a delete that fails in the middle nor a file the storage failed to make reaches the committed save, an Unmount never keeps an emptied save for a later Commit, and a
stop or a full storage at any single change to the disk leaves the old save or the new one, whole. The host's own code, built for this computer
(dm/tools/tests/save_root_harness.py, with the tests)."""
import shutil
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / 'dm/tools/tests'))
from save_root_harness import SaveRootTests


@unittest.skipUnless(shutil.which('cc') and sys.platform != 'darwin', 'no C compiler, or a Mac (renamex_np in place of the journal)')
class SaveRoot(SaveRootTests, unittest.TestCase):
    HOST = Path(__file__).resolve().parents[2] / 'host'
    REFUSED = {1, 2}   # a failed copy or swap is answered to the game only; the player's notice comes with a failed write

    def own(self, what):
        r = self.run_(what, self.d / what); self.assertEqual(r.returncode, 0, r.stderr)

    def test_a_rename_into_a_save_that_is_read_only_is_refused(self): self.own('rename_ro')

    def test_a_save_whose_restore_the_launcher_did_not_finish_is_not_written(self): self.own('restore_left')

    def test_saves_committed_together_are_all_saved_or_none_with_a_failed_write(self): self.own('commit_list')

    def test_a_delete_the_storage_refused_is_not_committed_as_done(self): self.own('deletes')

    def test_a_stop_in_a_commit_of_two_saves_leaves_each_one_whole(self):
        def one(n):
            s = self.fresh('list', n); return self.run_('list', s, n).returncode, self.run_('looklist', s).returncode
        found = self.each(one, [(n,) for n in range(1, 80)]); seen = [x for c, x in found if c == 77]
        self.assertEqual(found[-1], (0, 12), 'the stops cover the whole run')
        self.assertEqual(set(seen), {10, 11, 12}, seen); self.assertEqual(seen, sorted(seen), 'the first one first, and never old again')


if __name__ == '__main__':
    unittest.main()
