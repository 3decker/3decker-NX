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


if __name__ == '__main__':
    unittest.main()
