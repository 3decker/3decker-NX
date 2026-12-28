"""The game page's card for an update that is missing (dev.peanuts.ui.MissingUpdate, GameSheet.missingCard): its rules on the JVM (MissingUpdateJvmTest), the
v0 rows it renumbers against the profiles, and the wiring: a picked file that is not the update changes nothing."""
import re
import shutil
import tempfile
import unittest
from pathlib import Path
import sys as _sys
_sys.path.append(str(Path(__file__).resolve().parents[2] / 'dm/tools/tests'))
import javarun  # noqa: E402  (UTF-8 javac/java and a timeout on every OS)

REPO = Path(__file__).resolve().parents[2]
APP = REPO / 'android/app/src'
UI = APP / 'main/java/dev/peanuts/ui'


def read(p):
    return Path(p).read_text(encoding='utf-8')


class MissingUpdate(unittest.TestCase):
    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
    def test_jvm(self):
        with tempfile.TemporaryDirectory(prefix='missingupdate_') as t:
            javarun.run(['javac', '-encoding', 'UTF-8', '-Xlint:all', '-Werror', '-d', t, str(UI / 'MissingUpdate.java'),
                         str(APP / 'jvmtest/java/dev/peanuts/ui/MissingUpdateJvmTest.java')], check=True)
            r = javarun.run(['java', '-cp', t, 'dev.peanuts.ui.MissingUpdateJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertRegex(r.stdout, r'^ok \d+')

    def test_the_renumbered_rows(self):
        rows = re.findall(r'ROW0\.put\("([0-9A-F]{16})", (\d+)L\)', read(UI / 'MissingUpdate.java'))
        self.assertTrue(rows)
        for title, version in rows:
            tsv = [line.split('\t') for line in read(REPO / f'dm/games/{title}/game.tsv').splitlines() if line.startswith('build\t')]
            self.assertEqual([r[1] for r in tsv].count('v0'), 1, f'{title}: one v0 row, which the entry stands for')
            for r in tsv:   # another version added later names its own number, an older one than the v0 row's
                if r[1] != 'v0':
                    self.assertTrue(0 < int(r[1][1:]) < int(version), f'{title}: {r[1]}')
            self.assertNotEqual(next(r[2] for r in tsv if r[1] == 'v0'), '1.0.0', title)
            self.assertRegex(read(REPO / f'dm/games/{title}/README.md'), rf'\b(v|version `?v?){version}\b', f'{title}: its README names the package version')

    def test_the_words_the_version_is_read_from(self):
        self.assertIn('", a version" : "a version of " + prof.name) + " this app has not been tested with', read(APP / 'main/java/dev/nxnative/android/DumpLayout.java'))

    def test_a_wrong_pick_changes_nothing(self):
        g = read(UI / 'GameSheet.java')
        picked = g[g.index('void picked(int request, File f) {'):]
        self.assertLess(picked.index('if (found == null) {'), picked.index('PeanutsPrefs.chosenUpdate(a, titleId, f.getPath());'), 'the choice is kept until the file is known to be the update')
        self.assertNotIn('new LibraryScanner.Source(f, LibraryScanner.UPDATE', picked, 'no made-up update v0')


if __name__ == '__main__':
    unittest.main()
