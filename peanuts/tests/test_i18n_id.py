"""3DECKER-NX: the Indonesian table (assets/3decker-nx/i18n/id.tsv) is whole: every text the Spanish table has, the same {} pieces, format marks, tags and line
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

# Rows that read the same in Indonesian: names (consoles, drivers, themes, game items) and words players use as they are
SAME = {
    '{} file, {}', 'update {} ({})', '{}, tab',
    'Mesa PanVK (zenithblue)', 'PanVK (FristOneRR)', 'PanVK for Mali (JimVulkan)', 'Turnip Gen8 (StevenMXZ)', 'Update {}.', 'Turnip Gen8 V41 (StevenMXZ)',
    '0.5x (default)', '0.75x (default)', '1 amiibo', '1 game', '1% low', '1.25x (default)', '1.5x (default)', '1x (default)', '2x (default)', '3DNX1.…',
    '? Block', 'Banana', 'Banner', 'Bat', 'Beta', 'Bob-omb', 'Brick', 'Build kit', 'Bullet Bill', 'CRT', 'Capture', 'Cheat', 'Chip', 'Chip ▲{}°', 'Coin Shell', 'Companion',
    'Controller', 'Dash Food', 'Data', 'Default', 'Default ({})', 'Disc {}', 'Docked', 'Docked (default)', 'Docked ▾', 'Dreamcast', 'Driver', 'Emulator', 'Error', 'FAQ',
    'File: {}', 'Filter', 'Fire Flower', 'Firmware', 'Flycast 2.7 5aa091fde6 (LibretroDroid 0.14.0)', 'Folder', 'Frame', 'Frame skip', 'GPU', 'Game', 'Game Boy Light', 'Game Boy Pocket', 'GameCube / Wii',
    'Golden Mushroom', 'Grid', 'Handheld', 'Handheld (default)', 'Handheld ▾', 'Hardcore', 'Host', 'Ice Flower', 'Input', 'Internet / Tailscale', 'LAP', 'LCD',
    'Lightning', 'Link Play', 'Live', 'Live ▾', 'Log ({})', 'Log, {}', 'Mega Mushroom', 'Menu', 'Minimal', 'Mod kit', 'Mod kit {}.', 'Mode', 'Mushroom', 'NES', 'Nintendo DS',
    'Normal', 'OK', 'Offline', 'Online', 'Overlay', 'PC', 'PSP', 'PanVK faux123 (rg556)', 'Panel', 'Per submission', 'PlayStation', 'Plum', 'Preset', 'RAM',
    'SOC', 'Sage', 'Sega', 'Select', 'Skin', 'Slot {}', 'Smooth Experience', 'Solid', 'Spiny Shell', 'Start', 'Super Horn', 'Super Nintendo', 'Super Star',
    'Switch (B/A, Y/X)', 'Switch 1 · {}', 'Switch 2 Edition', 'Switch {}', 'TV', 'Teal', 'Thai', 'Throttling', 'Triple Bananas', 'Triple Mushrooms',
    'Turnip (KIMCHI v26.0.0 R8)', 'Turnip (Mr. Purple T29)', 'Turnip 27.0 (Mr. Purple T31v2)', 'Turnip 27.0.0-R2 (StevenMXZ)', 'Turnip v27.0.0-R4-patched (StevenMXZ)', 'Turnip · {}',
    'Two Mushrooms', 'Update {}', 'Upscaler', 'Xbox (A/B, X/Y)', 'Xbox A/B', 'Zoom {} %', 'amiibo', 'file', 'tab', 'update {}', '{}\\nZip: {}',
    '{} (add-on {})', '{} (game {})', '{}, 3decker-NX. {}', '{}, GitHub', '{}, {} game', '★ {}',
}
# Longer than 1.4 times the Spanish and still the plain way to say it
LONG_OK = {'Thank you!'}


class Indonesian(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.es, cls.id = cu.table('es'), cu.table('id')

    def test_same_texts_as_spanish(self):
        self.assertEqual(sorted(set(self.es) - set(self.id))[:20], [])

    def test_marks_and_line_breaks_kept(self):
        for k, v in self.id.items():
            with self.subTest(key=k):
                self.assertEqual(sorted(MARKS.findall(k)), sorted(MARKS.findall(v)))
                self.assertEqual(k.count('\n'), v.count('\n'))
                self.assertEqual((k[:1] == ' ', k[-1:] == ' '), (v[:1] == ' ', v[-1:] == ' '))

    def test_nothing_empty_or_left_in_english(self):
        self.assertEqual([k for k, v in self.id.items() if not v.strip()], [])
        left = [k.replace('\n', '\\n') for k, v in self.id.items() if k == v]
        self.assertEqual(sorted(set(left) - SAME), [])

    def test_button_words_fit(self):
        buttons = set()
        for path in sorted(cu.JAVA.rglob('*.java')):
            for name, _, _, _, _, temps, _ in cu.calls(path.read_text(encoding='utf-8', errors='replace')):
                if name in BUTTON_CALLS:
                    buttons.update(t.replace(cu.PT, '') for t in temps)
        long = [(k, self.id[k]) for k in sorted(buttons - LONG_OK)
                if k in self.id and k in self.es and len(self.id[k]) > 10 and len(self.id[k]) > 1.4 * len(self.es[k])]
        self.assertEqual(long, [])


if __name__ == '__main__':
    unittest.main()
