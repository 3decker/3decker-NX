"""kofi.py and the app's row: nothing shows while there is no Ko-fi, and all the places name the same one.  python tools/release/test_kofi.py"""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / 'dm/tools/tests')]
import kofi   # noqa: E402

JAVA = 'android/app/src/main/java'
ABOUT = kofi.ROOT / JAVA / 'dev/peanuts/ui/AboutPage.java'


class Kofi(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        for f in (kofi.SOURCE, kofi.FUNDING, kofi.README, kofi.JAVA):
            (self.root / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(kofi.ROOT / f, self.root / f)

    def text(self, f):
        return (self.root / f).read_text(encoding='utf-8')

    def test_the_repository_says_one_thing(self):
        self.assertEqual(kofi.wrong(kofi.ROOT), [])

    def test_nothing_shows_without_a_user(self):
        kofi.put(self.root, kofi.UNSET)
        self.assertEqual(re.sub('#.*', '', self.text(kofi.FUNDING)).split(), ['ko_fi:'])
        self.assertIn(f'{kofi.BEGIN}\n{kofi.END}', self.text(kofi.README))
        self.assertNotIn(kofi.UNSET, self.text(kofi.README))
        self.assertIn('USER = "KOFI_USER"', self.text(kofi.JAVA))

    def test_set_and_taken_away(self):
        kofi.put(self.root, kofi.UNSET)
        before = {f: self.text(f) for f in (kofi.FUNDING, kofi.README, kofi.JAVA)}
        kofi.put(self.root, 'some_user1')
        self.assertEqual(kofi.wrong(self.root), [])
        self.assertIn('\nko_fi: some_user1\n', self.text(kofi.FUNDING))
        self.assertEqual(self.text(kofi.README).count('https://ko-fi.com/some_user1'), 1)
        self.assertIn('https://ko-fi.com/igawa6', self.text(kofi.README))   # theirs stays
        (self.root / kofi.FUNDING).write_text('ko_fi: other\n', encoding='utf-8')
        self.assertEqual(kofi.wrong(self.root), [kofi.FUNDING])
        kofi.put(self.root, kofi.UNSET)
        self.assertEqual({f: self.text(f) for f in before}, before)

    def test_a_link_is_not_a_user(self):
        was = self.text(kofi.README)
        for bad in ('https://ko-fi.com/a', 'a b', 'a/b', '"', ''):
            with self.assertRaises(ValueError):
                kofi.put(self.root, bad)
        self.assertEqual(self.text(kofi.README), was)

    def test_the_app(self):
        """About's row is made only from Kofi.page, which is null without a user, and no other page of the app names Ko-fi"""
        try:
            import javarun
        except ImportError:
            self.skipTest('no javarun')
        if not shutil.which('javac') and not getattr(javarun, 'JAVAC', None):
            self.skipTest('no JDK')
        with tempfile.TemporaryDirectory() as d:
            files = [kofi.ROOT / kofi.JAVA, kofi.ROOT / 'android/app/src/jvmtest/java/dev/peanuts/ui/KofiJvmTest.java']
            javarun.run(['javac', '-encoding', 'UTF-8', '-d', d, *map(str, files)], check=True)
            out = javarun.run(['java', '-cp', d, 'dev.peanuts.ui.KofiJvmTest'], check=True, capture_output=True, text=True).stdout
        user = (kofi.ROOT / kofi.SOURCE).read_text(encoding='utf-8').strip()
        self.assertEqual(out.strip(), 'page ' + ('null' if user == kofi.UNSET else 'https://ko-fi.com/' + user))
        about = ABOUT.read_text(encoding='utf-8')
        self.assertEqual(about.count('Kofi.'), 2)
        self.assertRegex(about, r'String kofi = Kofi\.page\(Kofi\.USER\);[^\n]*\n\s*if \(kofi != null\) PUi\.add\(info, linkRow\(a, "Support the project"')
        others = [p.name for p in (kofi.ROOT / JAVA).rglob('*.java') if p.name not in ('AboutPage.java', 'Kofi.java') and re.search(r'\bKofi\.|ko-fi', p.read_text(encoding='utf-8', errors='replace'))]
        self.assertEqual(others, [])


if __name__ == '__main__':
    unittest.main()
