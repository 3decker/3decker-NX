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
        """About's row is made only from Kofi.page, which is null without a user, and nothing else of the app names Ko-fi but the window that shows once"""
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
            files = [kofi.ROOT / JAVA / 'dev/nxnative/android/DonateRule.java', kofi.ROOT / 'android/app/src/jvmtest/java/dev/nxnative/android/DonateRuleJvmTest.java']
            javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', d, *map(str, files)], check=True)
            self.assertEqual(javarun.run(['java', '-cp', d, 'dev.nxnative.android.DonateRuleJvmTest'], check=True, capture_output=True, text=True).stdout.strip(), 'ok')
        user = (kofi.ROOT / kofi.SOURCE).read_text(encoding='utf-8').strip()
        self.assertEqual(out.strip(), 'page ' + ('null' if user == kofi.UNSET else 'https://ko-fi.com/' + user))
        about = ABOUT.read_text(encoding='utf-8')
        self.assertEqual(about.count('Kofi.page(Kofi.USER)'), 2)   # Overview's row, and the supporters' card (test_supporters.py)
        self.assertEqual(about.count('Kofi.'), 4)
        self.assertRegex(about, r'String kofi = Kofi\.page\(Kofi\.USER\);[^\n]*\n\s*if \(kofi != null\) PUi\.add\(info, linkRow\(a, "Support the project"')
        others = [p.name for p in (kofi.ROOT / JAVA).rglob('*.java') if p.name not in ('AboutPage.java', 'Kofi.java', 'DonateAsk.java', 'DonateRule.java') and re.search(r'\bKofi\.|ko-fi', p.read_text(encoding='utf-8', errors='replace'))]
        self.assertEqual(others, [])

    def test_the_window(self):
        """Seen before it shows, asks the one page and the one switch, sends nothing, in the app's languages; every start and every other window tells it"""
        here = kofi.ROOT / JAVA / 'dev/nxnative/android'
        ask, main = ((here / f).read_text(encoding='utf-8') for f in ('DonateAsk.java', 'MainActivity.java'))
        self.assertLess(ask.index('putBoolean(SEEN, true).commit()'), ask.index('new dev.peanuts.ui.Sheet(a)'))
        self.assertIn('DonateRule.due(Kofi.WINDOW, Kofi.page(Kofi.USER),', ask)
        self.assertNotRegex(ask, r'java\.net|\.post\(|setCancelable\(false\)')
        self.assertRegex(main, r'public void launch\(Game card\) \{\n\s+DonateAsk\.starting\(\)')
        self.assertRegex(main, r'Handoff switched\) \{\n(?:\s+if \(UpdateRestoreUi\.holds\([^\n]*\n)?\s+DonateAsk\.starting\(\)')
        for f, call in (('OpinionForm.java', 'static void notNow() { DonateAsk.covered();'), ('HomeTour.java', 'DonateAsk.covered();'), ('ReleasePage.java', 'DonateAsk.covered();')):
            self.assertIn(call, (here / f).read_text(encoding='utf-8'), f)
        texts = re.findall('"([^"]+)"', ask[ask.index('.setTitle('):ask.index('.show();')])
        self.assertEqual(len(texts), 6)   # title and message, each with the New Year's words, and the two buttons
        for lang in ('es', 'pt', 'id', 'ko', 'th', 'fr', 'ar', 'vi', 'ru'):
            rows = [x.split('\t')[0] for x in (kofi.ROOT / 'android/app/src/main/assets/3decker-nx/i18n' / f'{lang}.tsv').read_text(encoding='utf-8').splitlines()]
            for t in texts:
                self.assertEqual(rows.count(t), 1, (lang, t))


if __name__ == '__main__':
    unittest.main()
