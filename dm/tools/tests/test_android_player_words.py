"""What players read says what to tap: no message sends them to a script of the PC tools (only a Details line may name one)."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ASSETS = ROOT / 'android/app/src/main/assets/3decker-nx'
TABLES = ASSETS / 'i18n'
JAVA = ROOT / 'android/app/src/main/java'
SCRIPT = re.compile(r'scripts/|\w+\.py\b')


class PlayerWords(unittest.TestCase):
    def test_no_table_row_names_a_script(self):
        for table in sorted(TABLES.glob('*.tsv')):
            rows = [r for r in table.read_text(encoding='utf-8').split('\n') if '\t' in r and not r.startswith('#')]
            self.assertGreater(len(rows), 100, table.name)
            self.assertEqual([r for r in rows if SCRIPT.search(r)], [], table.name)

    def test_no_switch_2_string_names_a_script(self):
        files = sorted((ROOT / 's2/android/app/src/main/res').glob('values*/strings.xml'))
        self.assertGreater(len(files), 10)
        for f in files:
            self.assertEqual([x for x in re.findall(r'<string name="\w+">.*?</string>', f.read_text(encoding='utf-8'), re.S) if SCRIPT.search(x)], [], f.parent.name)

    def rows(self, path):
        return [r.split('\t') for r in path.read_text(encoding='utf-8').split('\n') if '\t' in r and not r.startswith('#')]

    def test_english_says_prepare(self):
        """english.tsv: the code's build shown as prepare; Build, Rebuild, Build anyway and Clear this build are left only as the names of the buttons on a game's page"""
        english = self.rows(ASSETS / 'english.tsv')
        spanish = {r[0] for r in self.rows(TABLES / 'es.tsv')}
        self.assertGreater(len(english), 300)
        self.assertEqual(len({r[0] for r in english}), len(english))
        for key, shown in english:
            self.assertIn(key, spanish)   # the key is a text of the code
            self.assertEqual(key.count('{}'), shown.count('{}'), key)
            left = re.sub(r'build IDs?|Build IDs|built-in|Built-in|Build anyway|Clear this build|\bBuild (?:after|asks|adds|makes|uses|joins)\b|› Build ›|where Build looks|Rebuild or Update shaders', '', shown)
            self.assertIsNone(re.search(r'\b(?:re)?(?:build|built)', left, re.I), shown)

    def test_a_games_page_keeps_its_words(self):
        page = (JAVA / 'dev/peanuts/ui/GameSheet.java').read_text(encoding='utf-8') + (JAVA / 'dev/peanuts/ui/GameAreas.java').read_text(encoding='utf-8')
        words = set(re.findall(r'"((?:[^"\\\n]|\\.)*)"', re.sub(r'"\s*\+\s*"', '', page)))
        self.assertEqual([k for k, _ in self.rows(ASSETS / 'english.tsv') if k in words], [])
        self.assertIn('Build anyway', words)

    def test_spanish_first_page_prepares(self):
        """A game is prepared in Spanish too: compilar is left for shaders, drivers and the app itself"""
        intro = (JAVA / 'dev/nxnative/android/ConsoleIntro.java').read_text(encoding='utf-8')
        self.assertIn('3decker-NX prepara cada juego de Switch', intro)
        self.assertNotIn('ompila', intro)

    def test_first_pages_in_every_language(self):
        """A console's first page is longer than the 600 characters Lang translates on the screen: both places that show it ask for its words, and each paragraph has its row"""
        app = JAVA / 'dev/nxnative/android'
        intro = (app / 'ConsoleIntro.java').read_text(encoding='utf-8')
        self.assertEqual(intro.count('.setMessage(shown(a, '), 2)
        self.assertEqual(intro.count('.setMessage('), 2)
        self.assertIn('Lang.any(c, text(key, false))', intro)
        self.assertIn('.setMessage(es ? msg : dev.peanuts.ui.Lang.any(a, msg))', (app / 'GameFileScan.java').read_text(encoding='utf-8'))   # as long with three damaged files
        pages = intro[intro.index('static String switchText('):intro.index('static String gbaText(')] + intro[intro.index('static String text('):intro.index('static void guide(')]
        english = {p for said in re.findall(r'(?<!case) : ?"((?:[^"\\]|\\.)*)"', re.sub(r'"\s*\+\s*"', '', re.sub(r'\s*\n\s*:', ' :', pages))) for p in said.split('\\n\\n') if p}
        self.assertEqual(len(english), 16, sorted(english))   # Switch 1 and 2, GameCube and Wii, Wii U, 3DS
        for lang in ('pt', 'fr', 'id', 'ko', 'th', 'ar', 'vi', 'ru'):
            rows = dict(r[:2] for r in self.rows(TABLES / (lang + '.tsv')))
            self.assertEqual([p for p in sorted(english) if not rows.get(p) or rows[p] == p], [], lang)

    def test_long_composed_texts_ask_for_their_words(self):
        """The readiness check's notice and details, the saves folder's summaries and the storage list: put together while the app runs, over 600 characters at times"""
        app = JAVA / 'dev/nxnative/android'
        game, saves, storage = ((app / f).read_text(encoding='utf-8') for f in ('GameActivity.java', 'DefaultSaves.java', 'StorageUi.java'))
        self.assertIn('Lang.format(this, "Missing: {}.", titles) + dev.peanuts.ui.Lang.any(this, m.substring(1))', game)
        self.assertEqual(game.count('append(line(a, c))'), 2)
        self.assertEqual(saves.count('.setMessage(dev.peanuts.ui.Lang.any(a, s.toString()))'), 2)
        self.assertIn('confirmDanger(a, title, dev.peanuts.ui.Lang.any(a, m.toString())', storage)
        ready = (app / 'Readiness.java').read_text(encoding='utf-8')
        keys = {'This device lacks it; this game needs it.', 'Missing: this game runs without it, with less.', '({} not reported, needs {})', '({} reports {}, needs {})', '({}: not reported, needs {})', '({}: reports {}, needs {})', '(memory in GiB: not reported, needs {})', '(memory in GiB: reports {}, needs {})', 'Missing: {}.'}
        for what in re.findall(r'new Req\(true, "[^"]+", "[^"]+", "([^"+]+)"\)', ready):
            title, why = what.split(': ', 1)
            keys |= {title, why[0].upper() + why[1:] + '.'}
        self.assertGreater(len(keys), 20)
        for table in sorted(TABLES.glob('*.tsv')):
            self.assertEqual(sorted(keys - {r[0] for r in self.rows(table)}), [], table.name)

    def test_marks_stay_on_the_screen(self):
        """What is copied or shared from a page goes without the direction characters Arabic texts have on the screen; the readiness report goes in English, as the check wrote it"""
        for f in sorted(JAVA.rglob('*.java')):   # a new place that copies a page's text has to ask for the plain one
            for n, line in enumerate(f.read_text(encoding='utf-8').split('\n'), 1):
                if re.search(r'newPlainText\(|EXTRA_TEXT,', line) and re.search(r'getText\(\)|Lang\.|\bt\(a, "', line):
                    self.assertIn('ArabicText.plain(', line, f'{f.name}:{n}')
        self.assertIn('EXTRA_TEXT, dev.peanuts.ui.ArabicText.plain(text)', (JAVA / 'dev/nxnative/android/CommunitySettings.java').read_text(encoding='utf-8'))
        self.assertIn('setCustomSelectionActionModeCallback(new PlainCopy(t))', (JAVA / 'dev/peanuts/ui/Rtl.java').read_text(encoding='utf-8'))
        ready = (JAVA / 'dev/nxnative/android/Readiness.java').read_text(encoding='utf-8')
        self.assertNotIn('shown(', ready[ready.index('static String report('):])


if __name__ == '__main__':
    unittest.main()
