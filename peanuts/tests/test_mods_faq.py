"""3DECKER-NX: the players' FAQ about mods says what the app does: its downloads, by the names the app shows, and its limits."""
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MODS = REPO / 'android/app/src/main/java/dev/peanuts/mods'


class ModsFaq(unittest.TestCase):
    def test_the_downloads_are_in_it(self):
        faq = ' '.join((REPO / 'peanuts-docs/players/faq/mods-and-cheats.md').read_text(encoding='utf-8').split())
        part = faq[faq.index('### Can the app find or download mods for me?'):faq.index("### Where are a game's mods and cheats?")]
        self.assertNotIn('never downloads', part)
        ui = ''.join((MODS / n).read_text(encoding='utf-8') for n in ('CheatImportUi.java', 'ModListUi.java'))
        for name in ('Download mods', 'Download cheats', 'Open page', 'Graphics'):
            self.assertIn('"%s"' % name, ui)
            self.assertIn('**%s**' % name, part)
        self.assertIn('GameBanana', part)
        self.assertIn('The photos come from GameBanana too', part)
        self.assertIn('.disable_gb1click', (MODS / 'ModFetch.java').read_text(encoding='utf-8'))
        self.assertIn('asks apps not to download it', part)
        code = (MODS / 'ModImporter.java').read_text(encoding='utf-8')
        self.assertIn('%d GB or' % int(re.search(r'MAX_BYTES = (\d+)L << 30', code).group(1)), part)
        self.assertIn('{:,} files'.format(int(re.search(r'MAX_FILES = ([\d_]+)', code).group(1).replace('_', ''))), part)


if __name__ == '__main__':
    unittest.main()
