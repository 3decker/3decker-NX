"""supporters.py and the app's card: nothing shows without names, the README and the app say what docs/supporters.txt says, and a name is only text.
The names here are made up.  python tools/release/test_supporters.py"""
import html
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / 'dm/tools/tests')]
import kofi   # noqa: E402
import supporters as S   # noqa: E402

APP = S.ROOT / 'android/app/src'
UI = APP / 'main/java/dev/peanuts/ui'
SIXTY = [f'Example Player {i}' if i % 7 else f'Example Player With A Long Name {i}' for i in range(1, 61)]
ODD = ['Example_*Player*_', '<b>Example</b> Player', '`Example` [Player](x)', '#1 Example Player', '| Example | ~~Player~~', '&lt;Example&gt; Player', 'Éxample Pläyer', '예시 플레이어', 'لاعب مثال', '🎮 Example']


class Supporters(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        for f in (S.SOURCE, S.README, S.ASSET, kofi.SOURCE):
            (self.root / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(S.ROOT / f, self.root / f)

    def text(self, f):
        return (self.root / f).read_bytes().decode('utf-8')

    def put(self, people):
        (self.root / S.SOURCE).write_bytes(('# a note\n#\n\n' + ''.join(p + '\n' for p in people)).encode('utf-8'))
        S.write(self.root)
        self.assertEqual(S.wrong(self.root), [])
        return self.text(S.README).split(S.BEGIN + '\n')[1].split(S.END)[0]

    def shown(self, part):
        return part.rsplit('<p align="center">\n', 1)[1].split('\n</p>')[0]

    def test_the_repository_says_one_thing(self):
        self.assertEqual(S.wrong(S.ROOT), [])
        self.assertFalse([n for n in S.names(S.ROOT) if re.search('(?i)example', n)], 'no made-up name is published')

    def test_nothing_shows_without_names(self):
        self.assertEqual(self.put([]), '')
        self.assertEqual(self.text(S.ASSET), '')
        self.assertNotIn('Supporters', self.text(S.README))
        about = (UI / 'AboutPage.java').read_text(encoding='utf-8')
        card = about[about.index('private static View supporters('):]
        self.assertLess(card.index('if (all.isEmpty()) return null;'), card.index('section(a, "Supporters")'))
        self.assertIn('if (supporters != null) PUi.add(body, supporters, 12);', about)

    def test_one_and_sixty(self):
        empty = self.put([])
        for people in (SIXTY[:1], SIXTY):
            part = self.put(people)
            self.assertEqual(part.count('<h3 align="center">Supporters</h3>'), 1)
            self.assertIn('Donating is voluntary and unlocks no extra features', part)
            shown = self.shown(part)
            self.assertEqual([html.unescape(x) for x in shown.split(' &middot;\n')], people)
            self.assertEqual(self.text(S.ASSET).splitlines(), people)
        self.assertEqual(self.put([]), empty)

    def test_only_its_part_of_the_readme_changes(self):
        was = self.text(S.README)
        before, after = was.split(S.BEGIN + '\n')[0], was.split(S.END)[1]
        part = self.put(SIXTY)
        self.assertEqual(self.text(S.README), before + S.BEGIN + '\n' + part + S.END + after)
        self.assertNotIn('igawa6', part)
        self.assertEqual(was.count(S.BEGIN), 1)
        self.assertEqual(was.split(kofi.END)[1].split(S.BEGIN)[0].strip(), '', "right under 3decker's Ko-fi button and its note")
        self.assertTrue(was.index(S.BEGIN) < was.index("## What's new") < was.index('https://ko-fi.com/igawa6'), "at the top, away from igawa6's Ko-fi")
        self.assertIn('''>3decker's Ko-fi</a>''', part)

    def test_names_are_text(self):
        shown = self.shown(self.put(ODD))
        self.assertNotRegex(re.sub(r'&(?:#\d+|middot);', '', shown), r'[<>*_`\[\]()#|~&]')
        self.assertEqual([html.unescape(x).strip('\u2068\u2069') for x in shown.split(' &middot;\n')], ODD)
        self.assertEqual(self.text(S.ASSET).splitlines(), ODD)

    def test_what_is_not_a_name(self):
        was = self.text(S.README)
        for bad in ('E' * 41, 'example@example.com', '@example', 'https://example.com', 'www.example', 'example.com', 'Example 5 €', '$5 Example', 'Example 10 USD', 'Exam\u202eple', 'Exam\u200bple', '...',
                    'E' + '\u0301' * 6, 'a\tb', 'Example Player\nexample player'):
            (self.root / S.SOURCE).write_bytes((bad + '\n').encode('utf-8'))
            with self.assertRaises(ValueError, msg=repr(bad)):
                S.write(self.root)
        self.assertEqual(self.text(S.README), was)

    def test_a_change_by_hand_is_seen(self):
        self.put(SIXTY[:2])
        (self.root / S.ASSET).write_text('Example Player 1\n', encoding='utf-8')
        self.assertEqual(S.wrong(self.root), [S.ASSET])

    def test_the_app(self):
        """The card uses the page Kofi names, shows a name as it is written (Lang.name: never translated, nothing to tap) and its texts are in the app's languages"""
        about = (UI / 'AboutPage.java').read_text(encoding='utf-8')
        card = about[about.index('private static View supporters('):about.index('/** A contributor:')]
        self.assertIn('PUi.chip(a, Lang.name(n))', card)
        self.assertIn('String kofi = Kofi.page(Kofi.USER);', card)
        self.assertNotRegex(card, r'https?:|setOnClickListener|Html')
        self.assertIn(f'ASSET = "{S.ASSET.split("assets/")[1]}"', (UI / 'Supporters.java').read_text(encoding='utf-8'))
        for lang in ('es', 'pt', 'id', 'ko', 'th', 'fr', 'ar', 'vi', 'ru'):
            rows = [x.split('\t')[0] for x in (APP / 'main/assets/3decker-nx/i18n' / f'{lang}.tsv').read_text(encoding='utf-8').splitlines()]
            for t in re.findall(r'(?:section|small)\(a, "([^"]+)"', card):
                self.assertEqual(rows.count(t), 1, (lang, t))

    @unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
    def test_the_app_reads_them(self):
        import javarun
        with tempfile.TemporaryDirectory() as d:
            javarun.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', d, str(UI / 'Supporters.java'), str(APP / 'jvmtest/java/dev/peanuts/ui/SupportersJvmTest.java')], check=True)
            for people in ([], SIXTY[:1], SIXTY, ODD):
                self.put(people)
                out = javarun.run(['java', '-cp', d, 'dev.peanuts.ui.SupportersJvmTest', str(self.root / S.ASSET)], check=True, capture_output=True, text=True).stdout
                self.assertEqual(out.splitlines(), ['name ' + p for p in people] + ['ok'])


if __name__ == '__main__':
    unittest.main()
