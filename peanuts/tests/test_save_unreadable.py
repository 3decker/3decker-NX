"""A save folder that cannot be read for a moment (no file descriptor left, an I/O error on shared storage) is not an empty one (#4112). Each case stops a swap,
a restore, the backup before a new build's first start or the one-time copy of an old save beside a folder without its read permission (its names cannot be listed)
or without its search permission (its names are there, its files cannot be looked up). That try must stop and lose nothing; the next one, with the folder readable
again, must finish it. SaveStore.java and SaveMigrate.java run on the JVM; the stopped swaps also go to the host's plat_swap_recover (plat_android.c, built for this
machine by test_android_saves.py's harness), as the two sides keep one journal. From peanuts-native #4172 (thehobbit85); here for the Switch 1 and the Switch 2 app.
Skipped without a JDK, on Windows, and for a user no permission stops (root)."""
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def saves_of(folder):
    """That side's test_android_saves.py: the host's journal code cut out of plat_android.c, tree() and its Java sources"""
    sys.path.insert(0, str(REPO / folder))
    try:
        spec = importlib.util.spec_from_file_location('saves_' + folder.split('/')[0], REPO / folder / 'test_android_saves.py')
        m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        return m
    finally: sys.path.pop(0)


S1, S2 = saves_of('dm/tools/tests'), saves_of('s2/dm/tools/tests')
tree = S1.tree

ID = '0100000000010000'
UNLISTED = 0o300   # list: no; look up, make, rename and delete in it: yes
NO_LOOKUP = 0o444   # list: yes; look up what is in it: no

# One line in ("command<tab>arguments"), one line out: the answer, or "refused: <message>"
DRIVER = '''package dev.nxnative.android;

import java.io.BufferedReader;
import java.io.File;
import java.io.IOException;
import java.io.InputStreamReader;
import java.util.List;

public final class SaveTry {
    private static String run(String[] c) throws Exception {
        switch (c[0]) {
            case "recover": return SaveStore.recover(new File(c[1])) ? "did" : "nothing";
            case "restore": {
                SaveStore.Restored r = SaveStore.restore(new File(c[1]), new File(c[2]), new File(c[3]), "20261230-120000");
                return "restored, before: " + (r.before == null ? "none" : r.before.name);
            }
            NEWBUILD
            case "migrate": {   // the app's save can be read again once the copy has begun: after the look at it, before the move into its place
                File app = new File(c[2]);
                Thread t = new Thread(() -> {
                    while (!SaveMigrate.staging(app).exists()) { try { Thread.sleep(1); } catch (InterruptedException e) { return; } }
                    if (!app.setReadable(true)) throw new IllegalStateException();
                });
                t.setDaemon(true);
                t.start();
                SaveMigrate.Result r = SaveMigrate.migrate(new File(c[1]), app);
                t.interrupt();
                return r.toString();
            }
            default: throw new IllegalArgumentException(c[0]);
        }
    }

    public static void main(String[] args) throws Exception {
        BufferedReader in = new BufferedReader(new InputStreamReader(System.in));
        for (String l; (l = in.readLine()) != null;) {
            String out;
            try { out = run(l.split("\\t")); } catch (IOException e) { out = "refused: " + e.getMessage(); }
            System.out.println(out.replace('\\n', ' '));
            System.out.flush();
        }
    }
}
'''


def put(d, files):
    d.mkdir(parents=True, exist_ok=True)
    for k, v in files.items():
        if v is None: (d / k).mkdir(parents=True, exist_ok=True)
        else: (d / k).parent.mkdir(parents=True, exist_ok=True); (d / k).write_bytes(v)
    return d


def swap(root, old, suffix, new, k):
    """A swap stopped with marker .pend<k>: the save, its complete copy <save><suffix>; returns the save"""
    s = put(root / 'saves' / ID, old); a = put(Path(str(s) + suffix), new)
    Path(f'{s}.pend{k}').write_text(str(a))
    return s


OLD = {'slot0.bin': b'old', 'stale.bin': b'stale'}
NEW = {'slot0.bin': b'new', 'd': None, 'd/x.bin': b'x'}
KEEP = b'\0'.join([b'keep.bin', b'slot0.bin', b'sub/', b'sub/y.bin']) + b'\0'

# name -> (the save, the copy's suffix, the copy, the marker, the unreadable folder below the save's parent, its mode, the save after)
SWAPS = {
    'the whole copy, before stage 1': (OLD, '.restore', NEW, 1, ID + '.restore', UNLISTED, NEW),
    'the whole copy of a first save': ({}, '.restore', NEW, 1, ID + '.restore', UNLISTED, NEW),
    'files of a delta copy': ({**OLD, 'keep.bin': b'keep'}, '.new', {'slot0.bin': b'new', 'sub/y.bin': b'y', '.dm-keep': KEEP}, 1, ID + '.new', NO_LOOKUP,
                              {'keep.bin': b'keep', 'slot0.bin': b'new', 'sub': None, 'sub/y.bin': b'y'}),
    'a folder of the save, stage 1': ({**OLD, 'old/gone.bin': b'gone'}, '.restore', {**NEW, 'old': None}, 1, ID + '/old', UNLISTED, {**NEW, 'old': None}),
    'a folder the copy lacks, stage 1': ({**OLD, 'gone/x.bin': b'gone'}, '.restore', NEW, 1, ID + '/gone', UNLISTED, NEW),
    'the whole copy, stage 2': ({'slot0.bin': b'old'}, '.new', NEW, 2, ID + '.new', UNLISTED, NEW),
    'a folder of the copy, stage 2': ({'slot0.bin': b'old'}, '.new', NEW, 2, ID + '.new/d', UNLISTED, NEW),
}


NEWBUILD = 'case "newbuild": return "backups: " + SaveStore.beforeNewBuild(new File(c[1]), List.of(), new File(c[2]), "20261230-120000", new File(c[3]), "build 2").size();'


class Cases:
    side, sources, newbuild, swaps = S1, ('SaveStore', 'CopyTree', 'SaveMigrate'), NEWBUILD, SWAPS

    @classmethod
    def setUpClass(cls):
        t = tempfile.TemporaryDirectory(); cls.addClassCleanup(t.cleanup)
        d = Path(t.name)
        (d / 'locked').mkdir(); (d / 'locked').chmod(UNLISTED)
        try: os.listdir(d / 'locked')
        except PermissionError: pass
        else: raise unittest.SkipTest('this user may list a folder without its read permission (root): nothing unreadable can be set up')
        finally: (d / 'locked').chmod(0o755)
        (d / 'SaveTry.java').write_text(DRIVER.replace('NEWBUILD', cls.newbuild))
        srcs = [str(cls.side.SRC / f'{n}.java') for n in cls.sources] + ([str(cls.side.WORDS)] if hasattr(cls.side, 'WORDS') else [])
        subprocess.run(['javac', '-Xlint:all,-try', '-Werror', '-encoding', 'UTF-8', '-d', str(d / 'classes'), *srcs, str(d / 'SaveTry.java')], check=True)
        cls.java = subprocess.Popen(['java', '-cp', str(d / 'classes'), 'dev.nxnative.android.SaveTry'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        cls.addClassCleanup(cls.java.communicate)   # closes its input: it ends
        cls.host = None
        if shutil.which('cc'):
            (d / 'recover.c').write_text(cls.side.HARNESS % cls.side.swap_code())
            subprocess.run(['cc', '-std=gnu11', '-w', '-o', str(d / 'recover'), str(d / 'recover.c')], check=True)
            cls.host = d / 'recover'

    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup)
        self.d = Path(t.name)

    def ask(self, *args):
        assert self.java.stdin is not None and self.java.stdout is not None
        self.java.stdin.write('\t'.join(map(str, args)) + '\n'); self.java.stdin.flush()
        return self.java.stdout.readline().rstrip('\n')

    def host_recover(self, save):
        return subprocess.run([str(self.host), str(save)], capture_output=True, text=True, check=True).stdout

    def app_recover(self, save):
        return self.ask('recover', save)

    def unreadable(self, folder, mode, attempt, *args):
        """What one attempt says while folder has that mode; its own mode is back afterwards"""
        before = folder.stat().st_mode & 0o777
        folder.chmod(mode)
        try: return attempt(*args)
        finally:
            if folder.exists(): folder.chmod(before)

    def stopped_swaps(self, recover):
        for name, (old, suffix, new, k, folder, mode, after) in self.swaps.items():
            with self.subTest(name):
                s = swap(self.d / name.replace(' ', '-'), old, suffix, new, k)
                said = self.unreadable(s.parent / folder, mode, recover, s)
                left = tree(s.parent)
                self.assertTrue(any(f'{ID}.pend{i}' in left for i in (1, 2)), f'the marker stays: {said!r} {left}')
                for f, v in after.items():   # every file of the new version is still there, in the copy or already in the save
                    self.assertIn(v, (left.get(f'{ID}{suffix}/{f}', b''), left.get(f'{ID}/{f}', b'')), f'{f} is gone: {said!r} {left}')
                if recover == self.app_recover: self.assertRegex(said, r'^refused: cannot (read|remove) ', 'the reason is said, with the folder')
                recover(s)
                for x in [s, s / 'd']:
                    if x.is_dir(): x.chmod(0o755)   # a folder the first try made has the mode this test gave the copy's
                self.assertEqual(tree(s), after, 'the next recovery makes the save the new version, file by file')
                self.assertEqual([x for x in tree(s.parent) if x.startswith(ID + '.')], [], 'no marker and no copy left')

    def test_launcher_finishes_a_stopped_swap(self):
        self.stopped_swaps(self.app_recover)

    def test_host_finishes_a_stopped_swap(self):
        if self.host is None: self.skipTest('no C compiler')
        self.stopped_swaps(self.host_recover)

    def test_no_restore_without_its_backup(self):
        s, src, backups = put(self.d / 'saves' / ID, OLD), put(self.d / 'picked', NEW), self.d / 'backups'
        said = self.unreadable(s, UNLISTED, self.ask, 'restore', src, s, backups)
        self.assertEqual((tree(s), sorted(backups.glob('*'))), (OLD, []), f'the save as it was, nothing done: {said!r}')
        self.assertRegex(said, r'^refused: cannot read ')
        self.assertEqual(self.ask('restore', src, s, backups), 'restored, before: 20261230-120000-before-restore')
        self.assertEqual(tree(s), NEW)
        self.assertEqual(tree(backups / '20261230-120000-before-restore/main'), OLD, 'the save it replaced')

    def test_first_start_of_a_new_build_is_backed_up_later(self):
        s, backups, stamp = put(self.d / 'saves' / ID, OLD), self.d / 'backups', self.d / 'starts/x.txt'
        said = self.unreadable(s, UNLISTED, self.ask, 'newbuild', s, backups, stamp)
        self.assertFalse(stamp.exists(), f'no backup made: the start is not noted: {said!r}')
        self.assertRegex(said, r'^refused: cannot read ')
        self.assertEqual(self.ask('newbuild', s, backups, stamp), 'backups: 1')
        self.assertEqual(tree(backups / '20261230-120000-before-update/main'), OLD)

    def test_an_old_save_never_replaces_an_unreadable_one(self):
        old = put(self.d / 'old' / ID, {f'f{i}.bin': b'%d' % i * 4096 for i in range(64)})
        app = put(self.d / 'saves' / ID, NEW)
        said = self.unreadable(app, UNLISTED, self.ask, 'migrate', old, app)
        self.assertTrue((app / 'slot0.bin').exists(), f'the app save is gone, {len(list(app.iterdir()))} files of the old one in its place: {said!r}')
        self.assertEqual(tree(app), NEW, 'the app save as it was')
        self.assertRegex(said, r'^FAILED: cannot read ')
        self.assertEqual(self.ask('migrate', old, app), 'APP_HAS_SAVE')


READY = os.name != 'nt' and shutil.which('javac') and shutil.which('java')


@unittest.skipUnless(READY, 'no JDK, or Windows')
class Switch1(Cases, unittest.TestCase):
    pass


@unittest.skipUnless(READY, 'no JDK, or Windows')
class Switch2(Cases, unittest.TestCase):
    """No delta copies and no backup before a new build's first start on this side"""
    side, sources, newbuild = S2, ('SaveStore', 'SaveMigrate'), ''
    swaps = {k: v for k, v in SWAPS.items() if 'delta' not in k}
    test_first_start_of_a_new_build_is_backed_up_later = None


if __name__ == '__main__':
    unittest.main()
