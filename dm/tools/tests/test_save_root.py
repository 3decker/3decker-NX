"""What a game deletes of its save, in dm/host: the root of the mount stays ("save:/" deleted with all in it was the end of saving until the next start), nothing is lost before the
Commit, neither a delete that fails in the middle nor a file the storage failed to make reaches the committed save, an Unmount never keeps an emptied save for a later Commit, and a
stop or a full storage at any single change to the disk leaves the old save or the new one, whole. The host's own code, built for this computer
(dm/tools/tests/save_root_harness.py, with the tests)."""
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from save_root_harness import OtherVersionTests, SaveRootTests


@unittest.skipUnless(shutil.which('cc') and sys.platform != 'darwin', 'no C compiler, or a Mac (renamex_np in place of the journal)')
class SaveRoot(SaveRootTests, unittest.TestCase):
    HOST = Path(__file__).resolve().parents[2] / 'host'

    def trace(self, what, make='make'):
        """What a Commit does to the disk, in order: [(what, path)], the save's own folder as 'save'"""
        s = Path(tempfile.mkdtemp(dir=self.d)) / 'save'; self.assertEqual(self.run_(make, s).returncode, 0); t = Path(str(s.parent) + '.txt')
        self.assertEqual(self.run_(what, s, TRACE=t).returncode, 0)
        root = s.parent.as_posix() + '/'
        return [(w, 'save/..' if p + '/' == root else p.replace(root, '')) for w, p in (l.split('\t') for l in t.read_text(encoding='utf-8').splitlines())]

    def test_what_a_commit_syncs_is_enough_for_a_power_cut(self):
        """A phone that loses power keeps only what was synced, in any order for the rest. So the new copy is synced whole before a marker names it, the marker before the save changes, and
        every folder of the save that changed before the marker that would do it again goes"""
        up = lambda p: p.rsplit('/', 1)[0] if '/' in p else 'save/..'
        mine = lambda p: p == 'save' or p.startswith('save/')
        for what in ('edit', 'mixed'):
            with self.subTest(what):
                t = self.trace(what); last = lambda path, end: max((i for i, e in enumerate(t[:end]) if e == ('sync', path)), default=-1)
                markers = [i for i, (w, p) in enumerate(t) if w == 'made' and '.pend' in p]
                self.assertEqual([t[i][1] for i in markers], ['save.pend2'] if what == 'edit' else ['save.pend1', 'save.pend2'])
                there = {}   # the new copy: each file's last write and each folder's last change
                for i, (w, p) in enumerate(t[:markers[0]]):
                    if not p.startswith('save.new'): continue
                    if w == 'gone': there.pop(p, None)
                    elif w in ('write', 'made'): there[p] = i
                    if w in ('gone', 'made') and p != 'save.new': there[up(p)] = i
                self.assertTrue({'save.new', 'save.new/a', 'save.new/d', 'save.new/d/b', 'save.new/e', 'save.new/e/f'} <= set(there))
                for p, i in there.items(): self.assertGreater(last(p, markers[0]), i, f'{p} is synced before the marker')
                changed = [i for i, (w, p) in enumerate(t) if w != 'sync' and mine(p)]
                for m in markers:   # a marker is on the storage, content and name, before anything it guards
                    nxt = min(i for i in changed + [i for i, e in enumerate(t) if e == ('gone', 'save.pend1')] if i > m)
                    self.assertGreater(last(t[m][1], nxt), m); self.assertGreater(last('save/..', nxt), last(t[m][1], nxt))
                def folders(a, b):   # each folder of the save changed between a and b was synced after that
                    for i in changed:
                        if a <= i < b: self.assertGreater(last(up(t[i][1]), b), i, f'{t[i]} is synced')
                end = t.index(('gone', 'save.pend2')); folders(0, end)
                if what == 'mixed':
                    folders(0, markers[1]); g = t.index(('gone', 'save.pend1')); self.assertGreater(last('save/..', min(i for i in changed if i > g)), g)
                self.assertFalse([i for i in changed if i > end]); self.assertGreater(last('save/..', len(t)), end, 'and the marker is gone for good when Commit returns')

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
