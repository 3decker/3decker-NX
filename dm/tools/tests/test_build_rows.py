"""A profile's `build` rows are split by tabs: "main=... sdk=..." with a space between is one build ID too long, and the app's build stops at it (gen_runtime_profile.py check-all)."""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[3]


class BuildRows(unittest.TestCase):
    def test_tabs(self):
        bad = [f'{f.parent.name}: {l[:90]}' for t in ('dm/games', 's2/dm/games') for f in sorted((ROOT / t).glob('*/game.tsv'))
               for l in f.read_text(encoding='utf-8').splitlines() if l.startswith('build\t') and re.search(r'[0-9a-f]{32} +\w+=', l)]
        self.assertEqual(bad, [])


if __name__ == '__main__':
    unittest.main()
