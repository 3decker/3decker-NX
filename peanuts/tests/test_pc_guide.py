"""3DECKER-NX: how the app tells players of 3decker-NX PC (PcGuide.java: when; PcTip.java: the window and the browser): the rules run on the JVM (PcGuideJvmTest, skipped
without a JDK); the wiring part checks that every place asks the one switch, that nothing is sent and that every text is in the app's seven tables. The guide's page (docs/pc)
is checked with them: both languages have the same parts, its pictures are there, and it links nothing but the project's own pages and the maker's of Android."""
import re
import shutil
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / 'dm/tools/tests'))
import javarun  # noqa: E402  UTF-8 javac/java and a timeout on every OS
MAIN = REPO / 'android/app/src/main/java/dev'
JAVA = MAIN / 'nxnative/android'
S2 = REPO / 's2/android/app/src/main/java/dev/nxnative/android'
I18N = REPO / 'android/app/src/main/assets/3decker-nx/i18n'


def read(p): return Path(p).read_text(encoding='utf-8')


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Jvm(unittest.TestCase):
    def test_when(self):
        with tempfile.TemporaryDirectory() as t:
            r = javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', t, str(JAVA / 'PcGuide.java'),
                             str(REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/PcGuideJvmTest.java')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = javarun.run(['java', '-ea', '-cp', t, 'dev.nxnative.android.PcGuideJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertTrue(r.stdout.startswith('ok '), r.stdout)


class Wiring(unittest.TestCase):
    def test_one_switch(self):
        """One constant, and every way in asks it"""
        self.assertEqual(len(re.findall(r'boolean ANNOUNCED = (?:true|false);', read(JAVA / 'PcGuide.java'))), 1)
        tip, sheet, s2 = read(JAVA / 'PcTip.java'), read(MAIN / 'peanuts/ui/GameSheet.java'), read(JAVA / 'S2.java')
        self.assertIn('if (!PcGuide.ANNOUNCED || FollowUp.windowShown() || !due(a)) return;', tip)
        self.assertIn('return PcGuide.window(PcGuide.ANNOUNCED,', tip)
        self.assertIn('return PcGuide.line(PcGuide.ANNOUNCED,', sheet)
        self.assertEqual(sheet.count('PcTip.open('), 1); self.assertIn('if (pc) quietWay(PcGuide.LINE, PcGuide.WHY,', sheet)
        self.assertEqual(sheet.count('if (pcGuide(building)) out.add('), 1)
        self.assertRegex(s2, r'private static void pcGuide\(\) \{\s+if \(!PcGuide\.ANNOUNCED\) return;')
        self.assertIn('if (pc != null && noProfile == null)', read(S2 / 'MainActivity.java'))
        users = sorted(p.name for p in MAIN.rglob('*.java') if re.search(r'\bPcTip\.|PcTip::', read(p)))
        self.assertEqual(users, ['GameSheet.java', 'OpinionForm.java', 'S2.java'])

    def test_never_in_the_way(self):
        """The window waits for a free Home, as the tutorial's, and nothing is sent"""
        tip = read(JAVA / 'PcTip.java')
        for w in ('FollowUp.windowShown()', 'FollowUp.owed()', 'OpinionForm.showing()', 'OpinionForm.busy(a) != null', 'setNegativeButton("Not now", null)', 'FollowUp.windowIsShown();'): self.assertIn(w, tip)
        self.assertNotRegex(tip + read(JAVA / 'PcGuide.java'), r'HttpURLConnection|java\.net|OpinionForm\.post')

    def test_texts(self):
        java = read(JAVA / 'PcTip.java')
        texts = re.findall(r'\.set(?:Title|Message|PositiveButton|NegativeButton)\("([^"]+)"', java) + re.findall(r'Lang\.format\(a, "([^"]+)"', java)
        guide = read(JAVA / 'PcGuide.java'); address = re.search(r'ADDRESS = "([^"]+)"', guide)[1]
        line = re.search(r'LINE = "([^"]+)"', guide)[1]; why = re.search(r'WHY = "([^"]+)" \+ ADDRESS', guide)[1] + address
        self.assertGreaterEqual(len(texts), 7)
        for w in (line, why): self.assertIn(f'S2Hooks.t(this, "{w}")', read(S2 / 'MainActivity.java'))   # the Switch 2 side's row in the same words: the same rows of the tables
        for lang in ('es', 'pt', 'id', 'ko', 'th', 'fr', 'ar', 'vi', 'ru'):
            t = dict(l.split('\t', 1) for l in read(I18N / f'{lang}.tsv').splitlines() if '\t' in l and not l.startswith('#'))
            for k in [*texts, line, why]:
                with self.subTest(lang=lang, text=k): self.assertIn(k, t)
            self.assertIn(address, t[why])


class Page(HTMLParser):
    def __init__(self, text):
        super().__init__(); self.links, self.images, self.lang, self.shape, self.depth = [], [], None, {'es': [], 'en': []}, 0
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'div' and a.get('data-only'): self.lang, self.depth = a['data-only'], 0
        if self.lang:
            if tag == 'div': self.depth += 1
            self.shape[self.lang].append(tag)
        if tag == 'a' and a.get('href'): self.links.append(a['href'])
        if tag == 'img': self.images.append((a['src'], a.get('alt')))

    def handle_endtag(self, tag):
        if self.lang and tag == 'div':
            self.depth -= 1
            if not self.depth: self.lang = None


class Guide(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.text = read(REPO / 'docs/pc/index.html'); cls.page = Page(cls.text)

    def test_two_languages(self):
        self.assertEqual(self.page.shape['es'], self.page.shape['en']); self.assertGreater(len(self.page.shape['es']), 50)

    def test_pictures(self):
        self.assertGreaterEqual(len(self.page.images), 8)
        used = set()
        for src, alt in self.page.images:
            with self.subTest(src): self.assertTrue(alt is not None)
            if src.startswith('../'): continue   # the site's own icon
            self.assertTrue((REPO / 'docs/pc' / src).is_file(), src); used.add(src)
        self.assertEqual(used, {p.relative_to(REPO / 'docs/pc').as_posix() for p in (REPO / 'docs/pc/img').rglob('*') if p.is_file()})

    def test_links(self):
        """The project's own pages only: never a place for games, keys or firmware"""
        for l in self.page.links:
            with self.subTest(l): self.assertRegex(l, r'^(#|\.\./|https://github\.com/3decker/3decker-NX(/|$))')

    def test_real_names(self):
        """Every button the guide names in bold with «» or quotes is a text of the program or of the app"""
        sys.path.insert(0, str(REPO / 'tools/pc-app')); import i18n   # pyright: ignore[reportMissingImports]
        for lang in ('es', 'en'):
            part = re.search(rf'<div data-only="{lang}".*?<!-- end {lang} -->', self.text, re.S)[0]
            names = {re.sub(r'\s+', ' ', x) for x in re.findall(r'<b class="pc">(.*?)</b>', part, re.S)}; have = set(i18n.languages()[lang].values())
            self.assertGreaterEqual(len(names), 12); self.assertEqual(sorted(n for n in names if n not in have), [], lang)


if __name__ == '__main__': unittest.main()
