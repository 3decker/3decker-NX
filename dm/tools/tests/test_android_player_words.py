"""What players read says what to tap: no message sends them to a script of the PC tools (only a Details line may name one)."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TABLES = ROOT / 'android/app/src/main/assets/3decker-nx/i18n'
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


if __name__ == '__main__':
    unittest.main()
