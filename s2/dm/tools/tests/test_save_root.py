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
from save_root_harness import EDIT, MIXED, NEW, NONE, OLD, SaveRootTests, build


@unittest.skipUnless(shutil.which('cc') and sys.platform != 'darwin', 'no C compiler, or a Mac (renamex_np in place of the journal)')
class SaveRoot(SaveRootTests, unittest.TestCase):
    HOST = Path(__file__).resolve().parents[2] / 'host'
    REFUSED = {1, 2}   # a failed copy or swap is answered to the game only; the player's notice comes with a failed write

    def own(self, what):
        r = self.run_(what, self.d / what); self.assertEqual(r.returncode, 0, r.stderr)

    def test_a_rename_into_a_save_that_is_read_only_is_refused(self): self.own('rename_ro')

    def test_a_save_whose_restore_the_launcher_did_not_finish_is_not_written(self): self.own('restore_left')

    def test_saves_committed_together_are_all_saved_or_none_with_a_failed_write(self): self.own('commit_list')

    def test_a_full_storage_in_a_commit_of_two_saves_leaves_each_one_whole(self):
        def one(n, k):   # from the n-th change on, k calls find it full
            s = self.fresh('listfull', n, k); return self.run_('list', s, -1, n, k).returncode, self.run_('looklist', s).returncode
        found = self.each(one, [(n, k) for n in range(1, 60) for k in (1, 2, 1 << 30)])
        self.assertLessEqual({x for _, x in found}, {10, 11, 12}, found)
        self.assertEqual([f for f in found if f[0] == 0 and f[1] != 12], [], 'a success that was none')
        self.assertIn((1, 10), found); self.assertIn((1, 11), found)

    def test_a_delete_the_storage_refused_is_not_committed_as_done(self): self.own('deletes')

    def test_a_stop_in_a_commit_of_two_saves_leaves_each_one_whole(self):
        def one(n):
            s = self.fresh('list', n); return self.run_('list', s, n).returncode, self.run_('looklist', s).returncode
        found = self.each(one, [(n,) for n in range(1, 80)]); seen = [x for c, x in found if c == 77]
        self.assertEqual(found[-1], (0, 12), 'the stops cover the whole run')
        self.assertEqual(set(seen), {10, 11, 12}, seen); self.assertEqual(seen, sorted(seen), 'the first one first, and never old again')


def tree(s):
    """Everything on the storage beside and in a save but the names of its folder: path → bytes (None: a folder) and the attributes the host keeps the guest's names in"""
    out = {}
    for p in sorted(s.parent.rglob('*')):
        attrs = {k: os.getxattr(p, k) for k in os.listxattr(p)} if hasattr(os, 'listxattr') else {}
        out[p.relative_to(s.parent).as_posix()] = (p.read_bytes() if p.is_file() else None, attrs)
    return out


OLD_HOST = os.environ.get('DM_OLD_HOST')   # the s2/dm/host folder of an earlier version (a checkout of its tag)


@unittest.skipUnless(OLD_HOST and SaveRoot.HOST.is_dir() and shutil.which('cc') and sys.platform != 'darwin', 'DM_OLD_HOST names no earlier version')
class OtherVersion(SaveRoot):
    """The saves of an earlier version and this one's are the same: each reads what the other wrote, also when the other was stopped or found the storage full at any change to the disk"""
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        (cls.d / 'old').mkdir(); cls.new, cls.old = cls.exe, build(Path(OLD_HOST), cls.d / 'old')

    def by(self, exe, *a):
        import subprocess
        return subprocess.run([exe, *map(str, a)], capture_output=True).returncode

    def test_the_same_bytes_and_an_old_save_read_unchanged(self):
        for what, last in (('make', OLD), ('edit', EDIT), ('mixed', MIXED), ('afresh', NEW), ('erase', NONE), ('folders', OLD)):
            with self.subTest(what):
                found = []
                for name, exe in (('old', self.old), ('new', self.new)):
                    s = self.d / f'bytes_{what}_{name}' / 'save'; s.parent.mkdir()
                    if what not in ('make', 'folders'): self.assertEqual(self.by(self.old, 'make', s), 0)
                    self.assertEqual(self.by(exe, what, s), 0); found.append((s, tree(s)))
                self.assertEqual(found[0][1], found[1][1], 'the two versions write the same')
                s = found[0][0]; stat = {p: p.stat().st_mtime_ns for p in s.rglob('*')}; saved = {k: v for k, v in found[0][1].items() if k.split('/')[0] == 'save'}
                self.assertEqual(self.by(self.new, 'open', s), last)
                self.assertEqual({k: v for k, v in tree(s).items() if k.split('/')[0] == 'save'}, saved)
                self.assertEqual({p: p.stat().st_mtime_ns for p in s.rglob('*')}, stat, 'opened, not written')
                self.assertEqual(self.by(self.old, 'open', found[1][0]), last)

    def test_each_finishes_what_the_other_left(self):
        def one(what, a, b, n, full):
            s = self.fresh('cross', what, a == self.old, n, full)
            self.by(a, what, s, *((-1, n) if full else (n,)))
            return what, n, full, self.by(b, 'look', s)
        for a, b in ((self.new, self.old), (self.old, self.new)):
            for what, last in (('edit', EDIT), ('mixed', MIXED), ('afresh', NEW), ('erase', NONE)):
                with self.subTest(what, writer='new' if a == self.new else 'old'):
                    found = self.each(one, [(what, a, b, n, full) for n in range(1, 60) for full in (0, 1)])
                    self.assertEqual([f for f in found if f[3] not in (OLD, last)], []); self.assertEqual({f[3] for f in found}, {OLD, last})

    def test_two_saves_committed_together_are_read_by_the_other(self):
        def one(n):
            s = self.fresh('crosslist', n); c = self.by(self.new, 'list', s, n); return c, self.by(self.old, 'looklist', s)
        found = self.each(one, [(n,) for n in range(1, 80)])
        self.assertEqual(found[-1], (0, 12)); self.assertEqual({x for _, x in found}, {10, 11, 12}, found)


if __name__ == '__main__':
    unittest.main()
