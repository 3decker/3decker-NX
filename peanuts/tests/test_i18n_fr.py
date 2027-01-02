"""3DECKER-NX: the French table (assets/3decker-nx/i18n/fr.tsv) is whole: every text the Spanish table has, the same {} pieces, format marks, tags and line
breaks, no row left in English unless it is a name or a word Indonesian players use as it is, and button words short enough for their buttons (1.4 times the
Spanish at most)."""
import pathlib
import re
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/i18n'))
import check_untranslated as cu   # noqa: E402

BUTTON_CALLS = ('setPositiveButton', 'setNegativeButton', 'setNeutralButton', 'button', 'iconButton', 'chip', 'action')
MARKS = re.compile(r'%(?:\d\$)?[sdf]|%%|</?[a-zA-Z][^>]*>|\{[a-z]+\}|\{\}')

# Rows that read the same in French: names (consoles, drivers, themes) and words that are French too or that players use as they are
SAME = {
    '{} axes', '{} images', '{} versions',
    'Mesa PanVK (zenithblue)', 'PanVK (FristOneRR)', 'PanVK for Mali (JimVulkan)', 'Turnip Gen8 (StevenMXZ)', 'Turnip Gen8 V41 (StevenMXZ)',
    ' · version ', '1 amiibo', '2 axes', '3 axes', '3DNX1.…', '4 axes', '5 axes', '6 axes', 'Accent', 'App', 'Auto', 'Bob-omb', 'Boomerang', 'Bronze',
    'Build kit', 'CRT', 'Capture', 'Centre', 'Cheat', 'Cheats', 'Code', 'Compact', 'Console', 'Consoles', 'Destination', 'Diagnostics', 'Dreamcast', 'Dynamic rendering',
    'Extras', 'FAQ', 'Firmware', 'Flycast 2.7 5aa091fde6 (LibretroDroid 0.14.0)', 'GNU General Public License, version 3', 'GPU', 'Game Boy Light', 'Game Boy Pocket', 'GameCube / Wii', 'Graphite', 'Guide',
    'Hardcore', 'Horizon', 'Internet / Tailscale', 'LCD', 'Link Play', 'Max', 'Menu', 'Minimal', 'Mode', 'Mods', 'Monochrome', 'NES', 'Nintendo DS', 'Normal',
    'Notes', 'OK', 'Orange', 'PC', 'PSP', 'Pack', 'Pack ({})', 'PanVK faux123 (rg556)', 'Pause', 'PlayStation', 'Portrait', 'Position', 'RAM', 'Rose', 'SOC',
    'Sega', 'Select', 'Site', 'Skin', 'Standard', 'Start', 'Sticks', 'Style', 'Super Nintendo', 'Surface', 'Switch (B/A, Y/X)', 'Switch 1 · {}', 'Switch 2 Edition',
    'Switch {}', 'TV', 'Title ID', 'Triangle', 'Turnip (KIMCHI v26.0.0 R8)', 'Turnip (Mr. Purple T29)', 'Turnip 27.0 (Mr. Purple T31v2)', 'Turnip 27.0.0-R2 (StevenMXZ)',
    'Turnip v27.0.0-R4-patched (StevenMXZ)', 'Turnip · {}', 'Upscaler', 'Version ', 'version ', 'Version {}', 'Versions', 'Versions…', 'Violet', 'Xbox (A/B, X/Y)',
    'Xbox A/B', 'amiibo', 'minutes', 'version {}, {}', '{}, 3decker-NX. {}', '{}, GitHub', '★ {}',
}
# Longer than 1.4 times the Spanish and still the plain way to say it
# the usual French word for Save has no shorter form, and "Move down {}" is only an icon button's spoken description
# "Download mods" is alone in its row, as wide as the page
LONG_OK = {'Save', 'Move down {}', 'Download mods'}


class French(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.es, cls.fr = cu.table('es'), cu.table('fr')

    def test_same_texts_as_spanish(self):
        self.assertEqual(sorted(set(self.es) - set(self.fr))[:20], [])

    def test_marks_and_line_breaks_kept(self):
        for k, v in self.fr.items():
            with self.subTest(key=k):
                self.assertEqual(sorted(MARKS.findall(k)), sorted(MARKS.findall(v)))
                self.assertEqual([m for m in MARKS.findall(k) if m == '{}' or m[0] != '{'], [m for m in MARKS.findall(v) if m == '{}' or m[0] != '{'])
                self.assertEqual(k.count('\n'), v.count('\n'))
                self.assertEqual((k[:1] == ' ', k[-1:] == ' '), (v[:1] == ' ', v[-1:] == ' '))

    def test_nothing_empty_or_left_in_english(self):
        self.assertEqual([k for k, v in self.fr.items() if not v.strip()], [])
        left = [k.replace('\n', '\\n') for k, v in self.fr.items() if k == v]
        self.assertEqual(sorted(set(left) - SAME), [])

    def test_button_words_fit(self):
        buttons = set()
        for path in sorted(cu.JAVA.rglob('*.java')):
            for name, _, _, _, _, temps, _ in cu.calls(path.read_text(encoding='utf-8', errors='replace')):
                if name in BUTTON_CALLS:
                    buttons.update(t.replace(cu.PT, '') for t in temps)
        long = [(k, self.fr[k]) for k in sorted(buttons - LONG_OK)
                if k in self.fr and k in self.es and len(self.fr[k]) > 10 and len(self.fr[k]) > 1.4 * len(self.es[k])]
        self.assertEqual(long, [])


if __name__ == '__main__':
    unittest.main()
