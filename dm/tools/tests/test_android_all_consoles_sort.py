"""All consoles' order (GameOrder.java with android/app/src/jvmtest's GameOrderJvmTest; discussion 56): last played first, the default, or Name A-Z by the rules of the
app's language; one choice, kept, for the page and for Home's All, and its words in every language. The JVM part is skipped without a JDK."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))   # python -I (release.ps1) leaves the script folder out
import javarun  # UTF-8 javac/java and a timeout on every OS

APP = Path(__file__).resolve().parents[3] / 'android/app/src'
J = APP / 'main/java/dev/nxnative/android'
TEST = APP / 'jvmtest/java/dev/nxnative/android/GameOrderJvmTest.java'


def read(name): return (J / name).read_text(encoding='utf-8')


class Wiring(unittest.TestCase):
    def test_one_kept_choice(self):
        page, home = read('AllGamesActivity.java'), read('HomeFront.java')
        self.assertIn('return !AZ.equals(prefs(c).getString(SORT, RECENT));', page)   # last played unless the player chose the other
        self.assertIn('putString(SORT, w == 0 ? RECENT : AZ)', page)
        self.assertIn('v -> sortSheet(this, () -> { sortItems(); render(); })', page)
        self.assertIn('GameOrder.<Item>order(recent(this), Lang.lang(this),', page)
        self.assertIn('action("Sort", () -> AllGamesActivity.sortSheet(a,', home)
        self.assertIn('GameOrder.<Entry>order(!ALL.equals(k) || AllGamesActivity.recent(a), Lang.lang(a),', home)
        self.assertIn('recent != AllGamesActivity.recent(a)', home)   # chosen on the page: Home's All is drawn again

    def test_words(self):
        for lang in ('es', 'pt', 'fr', 'id', 'ko', 'th', 'ar', 'vi', 'ru'):
            rows = (APP / f'main/assets/3decker-nx/i18n/{lang}.tsv').read_text(encoding='utf-8')
            for word in ('Sort', 'Last played', 'Name A–Z', 'Cancel'): self.assertIn(f'\n{word}\t', rows, lang)


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Order(unittest.TestCase):
    def test_jvm(self):
        with tempfile.TemporaryDirectory() as d:
            c = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', d, str(J / 'GameOrder.java'), str(TEST)], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = javarun.run(['java', '-Dstdout.encoding=UTF-8', '-cp', d, 'dev.nxnative.android.GameOrderJvmTest'], capture_output=True, text=True, encoding='utf-8')
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
