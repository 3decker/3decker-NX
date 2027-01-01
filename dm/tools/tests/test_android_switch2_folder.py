"""3DECKER-NX (issue #139): the Switch 2 games in the app's game folders get a card on the Switch 2 side by themselves. FoundList (s2) on the JVM: one card a game, a file is
opened once, a game the player removed stays removed, a file to import is only offered. And the wiring: the library's one scan finds them (no second walk), nothing is
prepared or imported without a tap, no new permission. Skipped without a JDK (the JVM part)."""
import re
import shutil
import tempfile
import unittest
from pathlib import Path
import javarun  # UTF-8 javac/java and a timeout on every OS

REPO = Path(__file__).resolve().parents[3]
S1 = REPO / 'android/app/src/main/java/dev'
S2 = REPO / 's2/android/app/src/main/java/dev/nxnative/android'
TEST = REPO / 's2/android/app/src/jvmtest/java/dev/nxnative/android/FoundListJvmTest.java'
STUB = '''package dev.nxnative.android;
final class Nup { static final String EXT_NSP = ".nsp"; }
final class PickedPath { static boolean importArchive(String n) { return n.matches("(?i).*\\\\.(xci|nsz|xcz)"); } }
'''


def read(p): return p.read_text(encoding='utf-8')


def body(text, head): return text.split(head)[1].split('\n    }\n')[0]


class Folder(unittest.TestCase):
    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
    def test_jvm(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'f').mkdir()
            (Path(d) / 'Stub.java').write_text(STUB, encoding='utf-8')
            r = javarun.run(['javac', '-Xlint:all,-auxiliaryclass', '-Werror', '-encoding', 'UTF-8', '-d', d + '/c', str(S2 / 'FoundList.java'), str(TEST), d + '/Stub.java'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = javarun.run(['java', '-cp', d + '/c', 'dev.nxnative.android.FoundListJvmTest', d + '/f'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertTrue(r.stdout.startswith('ok '), r.stdout)

    def test_the_stub_is_the_launcher_s(self):
        self.assertIn('return lower.endsWith(".xci") || lower.endsWith(".nsz") || lower.endsWith(".xcz");', read(S2 / 'PickedPath.java'))
        self.assertIn('EXT_NSP = ".nsp"', read(S2 / 'Nup.java'))

    def test_nothing_starts_by_itself(self):
        for f in ('FoundGames.java', 'FoundList.java'):
            for w in ('Ondevice', 'NspImport.start', 'PackService', 'startService', 'listFiles', 'FileOutputStream', 'Files.copy'): self.assertNotIn(w, read(S2 / f), f)

    def test_one_scan(self):
        scanner = read(S1 / 'peanuts/ui/LibraryScanner.java')
        self.assertIn('switch2Added(sources, switch2Waiting(sources, dev.nxnative.android.GamePagePort.switch2Listed(ctx))', body(scanner, '    List<Title> scan() {'))
        self.assertIn('if (waiting.isEmpty()) return waiting;', scanner, 'nothing new: the other side is not asked')
        self.assertIn('getMethod("take", android.content.Context.class, java.util.List.class)', read(S1 / 'nxnative/android/S2.java'))
        self.assertIn('public static List<String> take(Context c, List<String[]> found)', read(S2 / 'FoundGames.java'))

    def test_removed_stays_removed(self):
        self.assertIn('FoundGames.removed(c, gone);', body(read(S2 / 'Game.java'), 'static boolean remove(Context c'))
        replaced = body(read(S2 / 'MainActivity.java'), '    private void removeEntries(List<String> gameDirs) {')   # Replace, in Add game: the new dump's card comes with its pack
        self.assertLess(replaced.index('synchronized (Game.class)'), replaced.index('FoundGames.removed(this, gone);'))
        self.assertLess(replaced.index('FoundGames.removed(this, gone);'), replaced.index('\n        }\n'), 'inside the lock')

    def test_the_screens(self):
        main = read(S2 / 'MainActivity.java')
        add = body(main, '    void addGame() {')
        self.assertLess(add.index('if (found.isEmpty()) { pickNup(); return; }'), add.index('setItems('), 'with nothing found, Add game is as before')
        self.assertIn('if (gf != null) sys.addView(', main, "no row in Asterwake's own build")
        self.assertIn('getField("gameFolders").set(null, folders)', read(S1 / 'nxnative/android/S2.java'))
        self.assertIn('Consumer<android.app.Activity> gameFolders;', read(S2 / 'S2Hooks.java'))
        texts = re.findall(r'S2Hooks\.t\(this, "([^"]+)"\)', add) + re.findall(r'gf\.accept\(this\)\)\s+\.value\(S2Hooks\.t\(this, "([^"]+)"\)\)', main) + ['Game folders']
        self.assertEqual(len(texts), 4, texts)
        for t in sorted((REPO / 'android/app/src/main/assets/3decker-nx/i18n').glob('*.tsv')):
            for w in texts: self.assertIn('\n' + w + '\t', read(t), t.name)


if __name__ == '__main__':
    unittest.main()
