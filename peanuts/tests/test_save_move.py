"""A game's save carried over to another folder (SaveMove): Folders › Save folder › Default and a picked folder that holds a save ask before another save plays, and
Super Mario Maker 2's save goes to a folder other apps can open and back (SaveShare). The copies, also killed at many moments, run on the JVM (SaveMoveJvmTest;
skipped without a JDK)."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.append(str(REPO / 'dm/tools/tests'))
import javarun  # noqa: E402  (UTF-8 javac/java and a timeout on every OS)

PKG = 'java/dev/nxnative/android'
SRC = REPO / 'android/app/src/main' / PKG
S2 = REPO / 's2/android/app/src/main'
I18N = REPO / 'android/app/src/main/assets/3decker-nx/i18n'


def read(name, src=SRC):
    return (src / name).read_text(encoding='utf-8')


def between(text, start, end):
    i = text.index(start)
    return text[i:text.index(end, i)]


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class OnTheJvm(unittest.TestCase):
    def moves(self, src):
        test = REPO / 'android/app/src/jvmtest' / PKG / 'SaveMoveJvmTest.java'
        with tempfile.TemporaryDirectory() as t:
            out, data = Path(t, 'c'), Path(t, 'd')
            out.mkdir(), data.mkdir()
            srcs = [src / f for f in ('SaveStore.java', 'CopyTree.java', 'SaveMigrate.java', 'SavePick.java', 'SaveMove.java') if (src / f).is_file()] + [test]
            r = javarun.run(['javac', '-Xlint:all,-try', '-Werror', '-encoding', 'UTF-8', '-d', str(out), *map(str, srcs)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = javarun.run(['java', '-cp', str(out), 'dev.nxnative.android.SaveMoveJvmTest', str(data)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-3000:])
            self.assertIn('PASS', r.stdout)
            print(r.stdout.splitlines()[0])

    def test_switch_1(self):
        self.moves(SRC)

    def test_no_room_left(self):
        """Both modules on a storage of a few MB, filled up to other points each round (Linux, where a user can mount one)"""
        mount = ['unshare', '-rm', 'sh', '-c', 'mount -t tmpfs -o size=4m tmpfs "$1" && shift && exec "$@"', 'sh']
        with tempfile.TemporaryDirectory() as t:
            if not shutil.which('unshare') or subprocess.run(mount + [t, 'true'], capture_output=True).returncode: self.skipTest('no mount of its own')
            for name, src in (('s1', SRC), ('s2', S2 / PKG)):
                out, data = Path(t, name), Path(t, name + 'd')
                out.mkdir(), data.mkdir()
                srcs = [src / f for f in ('SaveStore.java', 'CopyTree.java', 'SaveMigrate.java', 'SavePick.java', 'SaveMove.java') if (src / f).is_file()]
                r = javarun.run(['javac', '-encoding', 'UTF-8', '-d', str(out), *map(str, srcs), str(REPO / 'android/app/src/jvmtest' / PKG / 'SaveMoveJvmTest.java')], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                r = javarun.run(mount + [str(data), 'java', '-XX:-UsePerfData', '-cp', str(out), 'dev.nxnative.android.SaveMoveJvmTest', 'full', str(data)], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-3000:])
                print(name, r.stdout.strip())

    @unittest.skipIf(os.name == 'nt', "the module's own SaveStore moves files over others with File.renameTo, which Windows refuses")
    def test_switch_2(self):
        self.moves(S2 / PKG)


class Wiring(unittest.TestCase):
    def test_both_modules_hold_the_same_mover(self):
        self.assertEqual((SRC / 'SaveMove.java').read_bytes(), (S2 / PKG / 'SaveMove.java').read_bytes())

    def test_no_older_save_plays_unasked(self):
        for f in (read('Folders.java'), read('Folders.java', S2 / PKG)):
            self.assertIn('saveDefault(a, g, choice); }', f, 'the Default button asks')
            self.assertNotRegex(f, r'd\[0\]\.dismiss\(\); pickSave\(a, g\.titleId, null\)')
            p = between(f, 'private static void savePicked(', 'private static void saveDefault(')
            self.assertLess(p.index('if (old != null && unread(a, old) || unread(a, dir)) return;'), p.index('SaveStore.hasFiles(dir)'), 'neither folder is called empty because it cannot be read')
            d = between(f, 'private static void saveDefault(', 'static void twoSaves(')
            self.assertLess(d.index('if (SavePick.holds(to)) { twoSaves('), d.index('.setNeutralButton('))
            self.assertIn('id.equalsIgnoreCase(g.titleId) ? unpickedSave(a, id, g.gameDir) : c.used;', d, "the default one, not the card's own pick again (SavePick.used)")
            self.assertLess(d.index('saveGoneDialog('), d.index('pick.run()'), 'a folder that cannot be read is not an empty one')
            q = between(f, 'static void twoSaves(', 'private static String saved(')
            self.assertIn('SaveMove.same(from, to)', q)
            self.assertTrue('saved(tf, size[0])' in q and 'saved(tt, size[1])' in q, 'date and size of each')
            b = [q.index(x) for x in ('.setPositiveButton(', 'carry(a, g, from, to, pick, then)', '.setNeutralButton(', '.setNegativeButton(')]
            self.assertEqual(b, sorted(b), 'the save played until now is the first choice')
            self.assertIn('if (!copies) cancel.run();', q, "a collection's save is not copied over")
            self.assertIn('(x, w) -> cancel.run()).show();', q, 'a Cancel is not an answer')
            self.assertLess(d.index('if (unread(a, c.dir())) return;'), d.index('pick.run()'), 'without the access a save looks like none')
            c = f[f.index('static void carry('):]
            self.assertIn('SaveMove.move(from, to, backups, SaveUi.stamp(), pick)', c)
            self.assertNotRegex(q + c, r'deleteTree|\.delete\(')
            self.assertEqual(between(f, 'private static void question(', 'private static void copySave(').count('SaveMove.size('), 2, "a collection's game: the sizes too")

    def test_the_folder_for_other_apps(self):
        s = read('SaveShare.java')
        self.assertEqual(re.findall(r'"(0100[0-9A-F]{12})"', s), ['01009B90006DC000'], 'only the game whose save other apps change')
        self.assertIn('SaveShare.row(this, saves, g);', read('MainActivity.java'))
        self.assertNotRegex(s, r'https?:|Intent|getPackageManager', 'names and opens no other app')
        self.assertNotRegex(s, r'SaveStore\.restore|copyTree|deleteTree|\.delete\(', "every copy is SaveMove's")
        e, b = between(s, 'private static void enter(', 'private static void told('), s[s.index('private static void back('):]
        self.assertIn('if (SavePick.holds(to)) Folders.twoSaves(', e)
        self.assertIn('pick, then, () -> {});', e, 'a Cancel does not show the steps for the other app')
        self.assertIn('Folders.carry(a, g, save, to, () -> Folders.pickSave(a, g.titleId, null)', b, 'back: one action, the folder picked last')
        for part in (e, b):
            self.assertEqual(part.count('if (!SaveUi.ready(a, g, "copy the save")) return;'), 2, 'not while the game runs, asked again after the sheet')

    def test_words(self):
        src = read('SaveShare.java') + between(read('Folders.java'), 'private static void saveDefault(', 'private static String saved(')
        said = {x for x in re.findall(r'(?:setTitle|setMessage|Button|any|format)\((?:a, )?"((?:[^"\\]|\\.)+)"[,)]', src) if x not in ('OK', 'Copy and use', 'Use it empty', 'Cancel')}
        self.assertGreater(len(said), 10)
        for l in ('es', 'pt', 'id', 'ko', 'th', 'fr', 'ar'):
            have = {r.split('\t')[0] for r in (I18N / (l + '.tsv')).read_text(encoding='utf-8').splitlines()}
            self.assertEqual(sorted(said - have), [], l)

    def test_words_of_the_switch_2_module(self):
        keys = set(re.findall(r'R\.string\.(save_pick_\w+)', read('Folders.java', S2 / PKG)))
        self.assertIn('save_pick_keep_there', keys)
        files = sorted((S2 / 'res').glob('values*/strings.xml'))
        self.assertGreater(len(files), 15)
        base = (S2 / 'res/values/strings.xml').read_text(encoding='utf-8')
        for f in files:
            t = f.read_text(encoding='utf-8')
            for k in keys:
                if 'default' not in k and k not in ('save_pick_copy_note', 'save_pick_keep_there', 'save_pick_comparing'): continue
                row = lambda x: re.search(r'<string name="%s">(.*?)</string>' % k, x)
                self.assertTrue(row(t), '%s %s' % (f.parent.name, k))
                self.assertEqual(sorted(re.findall(r'%\d\$s', row(t)[1])), sorted(re.findall(r'%\d\$s', row(base)[1])), '%s %s' % (f.parent.name, k))


if __name__ == '__main__':
    unittest.main()
