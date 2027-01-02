"""The consoles shown one at a time (android/app/new_consoles.tsv: PlayStation 2, Sega Saturn, Xbox 360): one word turns each on or off and nothing else does, one that is shown says
what a phone showed, and one that leaves an APK loses no save."""
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
SRC = REPO / 'android/app/src'
NX = SRC / 'main/java/dev/nxnative/android'
CLASS = {'ps2': 'Ps2', 'saturn': 'Saturn', 'x360': 'X360'}
UNTESTED = 'This is new: we have not tested it on a phone yet.'


def read(p):
    return Path(p).read_text(encoding='utf-8')


ROWS = {c[0]: c[1:] for c in (l.split('\t') for l in read(REPO / 'android/app/new_consoles.tsv').splitlines() if l and not l.startswith('#'))}


class NewConsoles(unittest.TestCase):
    def test_the_list(self):
        self.assertEqual(set(ROWS), set(CLASS))
        gradle = read(REPO / 'android/app/build.gradle')
        for key, (shown, aar, lib, switch) in ROWS.items():
            self.assertIn(shown, ('yes', 'no'), key)
            self.assertEqual(switch, 'nx' + CLASS[key])
            self.assertIn(f"new File(projectDir, '../{aar.removeprefix('android/')}')", gradle)
            self.assertEqual(gradle.count(f"nxNew('{switch}')"), 1)
            self.assertIn(f'"{lib}"', read(NX / (CLASS[key] + '.java')))

    def test_nothing_else_turns_one_on(self):
        for p in ('android/app/gradle.properties', 'android/gradle.properties', 'tools/release/release.ps1'):
            if (REPO / p).is_file():
                self.assertNotRegex(read(REPO / p), r'nx(Ps2|Saturn|X360)\b', p)

    def test_each_on_its_own(self):
        """None of the three asks for another: the AARs each needs are of consoles every APK has"""
        for key, name in CLASS.items():
            line = re.search(rf'^def nx{name} = (.*)$', read(REPO / 'android/app/build.gradle'), re.M)[1]
            for other in set(CLASS.values()) - {name}:
                self.assertNotIn('nx' + other, line, key)

    def test_a_console_that_is_shown_was_tried(self):
        intro = read(NX / 'ConsoleIntro.java')
        for key, name in CLASS.items():
            es, en = re.search(rf'if \(SmallFiles\.{name.upper()}\.equals\(key\)\) return es \? (.+?) : (.+);$', intro, re.M).groups()
            if ROWS[key][0] == 'no':
                continue
            with self.subTest(console=key):
                self.assertNotIn('UNTESTED', es + en, 'say what the phone showed (ConsoleIntro.onPhone)')
                for lang in ('pt', 'fr', 'id', 'ko', 'th', 'ar', 'vi', 'ru'):
                    self.assertEqual(read(SRC / 'main/assets/3decker-nx/i18n' / (lang + '.tsv')).count('\n' + en.strip('"') + '\t'), 1, lang)

    def test_the_line_is_translated(self):
        for lang in ('pt', 'fr', 'id', 'ko', 'th', 'ar', 'vi', 'ru'):
            self.assertEqual(read(SRC / 'main/assets/3decker-nx/i18n' / (lang + '.tsv')).count('\n' + UNTESTED + '\t'), 1, lang)

    def test_saves_of_one_that_left_are_still_copied(self):
        """Whether this APK has the console or not, and each folder once: a second time the .zip is refused, with every console's saves"""
        u = read(NX / 'UpdateSavesUi.java')
        self.assertIn('MAY_BE_AWAY = {SmallFiles.WS, SmallFiles.NGP, SmallFiles.LYNX, SmallFiles.PCE, SmallFiles.PS2, SmallFiles.SATURN, SmallFiles.X360}', u)
        loop = u[u.index('for (String k : MAY_BE_AWAY)'):][:500]
        self.assertIn('if (f.isDirectory()) l.add(', loop)
        for d in ('"saves"', '"states"', '"resume"', '"system/pcsx2/memcards"', '"system/Xenia-Edge/content"'):
            self.assertIn(d, loop)
        self.assertNotIn('Small.all()', u, 'an app without the small consoles (Pieces) would copy none of their saves')
        self.assertNotRegex(u, r'(Ps2|Saturn|X360)\.(present|ROW|content)')
        self.assertIn('Small.row(k); return s != null ? s.word', read(NX / 'AllGamesActivity.java'), 'named by its name, not its key, though the app has not it now')

    def test_no_keys_are_asked_for_without_switch(self):
        f = read(NX / 'FirstSteps.java')
        self.assertIn('boolean keys = !nx || ', f)
        self.assertIn('if (nx) card.addView(row(a, keys, ', f)


if __name__ == '__main__':
    unittest.main()
