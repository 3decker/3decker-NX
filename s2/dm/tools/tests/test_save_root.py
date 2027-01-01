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
from save_root_harness import OtherVersionTests, SaveRootTests, TraceTests


@unittest.skipUnless(shutil.which('cc') and sys.platform != 'darwin', 'no C compiler, or a Mac (renamex_np in place of the journal)')
class SaveRoot(TraceTests, SaveRootTests, unittest.TestCase):
    HOST = Path(__file__).resolve().parents[2] / 'host'
    ORDERED = ('edit',)   # one that deletes copies the save whole, and hle_fs.c syncs that

    def test_a_delete_the_storage_refused_is_not_committed_as_done(self): self.own('deletes')

    def test_a_commit_copies_only_what_changed(self): self.own('delta')

    def test_a_commit_syncs_only_what_it_changed(self):
        n = lambda t: sum(w == 'sync' for w, _ in t); few, many = n(self.trace('edit')), n(self.trace('edit', 'folders'))
        self.assertEqual(few, many, 'thirty more folders cost nothing'); self.assertEqual(n(self.trace('same', 'folders')), 0)


class Exchange:
    """The same on storage that exchanges two folders in one step: the save is never changed file by file there, and the version a Commit takes out is the next one's copy to write in"""
    ENV = {'EXCHANGE': '1'}
    KINDS = SaveRootTests.KINDS[:2] + (('edit2', SaveRootTests.KINDS[0][1]), ('mixed2', SaveRootTests.KINDS[1][1]), ('same2', SaveRootTests.KINDS[2][1]))

    def test_a_commit_copies_only_what_changed(self): self.own('spare')

    def test_a_commit_syncs_only_what_it_changed(self):
        n = lambda t: sum(w == 'sync' for w, _ in t)
        for what in ('edit2', 'mixed2'): self.assertEqual(n(self.trace(what)), n(self.trace(what, 'folders')), 'thirty more folders cost nothing')
        for what in ('same', 'same2'): self.assertEqual([e for e in self.trace(what, 'folders') if 'save.new' not in e[1] or e[0] == 'sync'], [])

    def test_what_a_commit_syncs_is_enough_for_a_power_cut(self):
        """Everything the new version got is synced before the exchange, and the exchange before anything else. Nothing changes the save itself"""
        up = lambda p: p.rsplit('/', 1)[0] if '/' in p else 'save/..'
        for what in ('edit', 'mixed', 'edit2', 'mixed2'):
            with self.subTest(what):
                t = self.trace(what); x = t.index(('swap', 'save.new')); self.assertEqual(t[x + 1:x + 3], [('swap', 'save'), ('sync', 'save/..')])
                last = lambda path: max((i for i, e in enumerate(t[:x]) if e == ('sync', path)), default=-1); there = {}
                for i, (w, p) in enumerate(t[:x]):
                    if w == 'sync' or not p.startswith('save.new/') or p in ('save.new/a', 'save.new/b') and ('swap', p) in t: continue   # (the two folders the storage is asked with)
                    if w == 'gone': there.pop(p, None)
                    else: there[p] = i
                    if w != 'write' and up(p) in there or up(p) == 'save.new': there[up(p)] = i
                self.assertTrue(there)
                for p, i in there.items(): self.assertGreater(last(p), i, f'{p} is synced before the exchange')
                self.assertEqual([e for e in t if (e[1] == 'save' or e[1].startswith('save/')) and e[0] not in ('sync', 'swap')], [])


@unittest.skipUnless(shutil.which('cc') and sys.platform == 'linux', 'renameat2 is Linux\'s')
class SaveRootExchange(Exchange, SaveRoot): pass


OLD_HOST = os.environ.get('DM_OLD_HOST')   # the s2/dm/host folder of an earlier version (a checkout of its tag)


@unittest.skipUnless(OLD_HOST and SaveRoot.HOST.is_dir() and shutil.which('cc') and sys.platform != 'darwin', 'DM_OLD_HOST names no earlier version')
class OtherVersion(OtherVersionTests, SaveRoot):
    OLD = OLD_HOST


@unittest.skipUnless(OLD_HOST and SaveRoot.HOST.is_dir() and shutil.which('cc') and sys.platform == 'linux', 'DM_OLD_HOST names no earlier version')
class OtherVersionExchange(Exchange, OtherVersion): pass


if __name__ == '__main__':
    unittest.main()
