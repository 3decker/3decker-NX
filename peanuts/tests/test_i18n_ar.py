"""3DECKER-NX: the Arabic table (assets/3decker-nx/i18n/ar.tsv) is whole: every text the Spanish table has, the same {} pieces, format marks, tags and line
breaks, no sentence left in English, the digits 0-9 and no direction characters (the code sets the direction), and button words short enough for their buttons.
And names inside a sentence, counted words, the search, dates and the windows' direction (ArabicJvmTest)."""
import os
import pathlib
import re
import shutil
import sys
import tempfile
import unicodedata
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/i18n'))
sys.path.insert(0, str(ROOT / 'dm/tools/tests'))
import check_untranslated as cu   # noqa: E402
import javarun   # noqa: E402
from test_android_hud import jar   # noqa: E402

BUTTON_CALLS = ('setPositiveButton', 'setNegativeButton', 'setNeutralButton', 'button', 'iconButton', 'chip', 'action')
MARKS = re.compile(r'%(?:\d\$)?[sdf]|%%|</?[a-zA-Z][^>]*>|\{[a-z]+\}|\{\}')
# Longer than the Spanish on screen and still the plain way to say it (a driver's name follows it)
LONG_OK = {'In use: {}'}


def width(s):
    # joined Arabic letters take about four fifths of a Latin one's width; marks above or below a letter take none
    return sum(0 if unicodedata.category(c) == 'Mn' else 0.8 if '\u0620' <= c <= '\u064a' else 1 for c in s)


class Arabic(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.es, cls.ar = cu.table('es'), cu.table('ar')

    def test_same_texts_as_spanish(self):
        self.assertEqual(sorted(set(self.es) - set(self.ar))[:20], [])

    def test_marks_and_line_breaks_kept(self):
        for k, v in self.ar.items():
            with self.subTest(key=k):
                self.assertEqual(sorted(MARKS.findall(k)), sorted(MARKS.findall(v)))
                self.assertEqual([m for m in MARKS.findall(k) if m == '{}' or m[0] != '{'], [m for m in MARKS.findall(v) if m == '{}' or m[0] != '{'])
                self.assertEqual(k.count('\n'), v.count('\n'))
                self.assertEqual((k[:1] == ' ', k[-1:] == ' '), (v[:1] == ' ', v[-1:] == ' '))

    def test_nothing_empty_or_left_in_english(self):
        self.assertEqual([k for k, v in self.ar.items() if not v.strip()], [])
        sentences = [k.replace('\n', '\\n') for k, v in self.ar.items()
                     if not re.search('[\u0620-\u064a]', v) and re.search(r'\b[a-z]{2,} [a-z]{2,} [a-z]{2,}\b', v)]
        self.assertEqual(sentences, [])

    def test_latin_digits_and_no_direction_characters(self):
        self.assertEqual([v for v in self.ar.values() if re.search('[\u0660-\u0669\u06f0-\u06f9\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069\ufb50-\ufdfb\ufe70-\ufefc]', v)], [])

    def test_button_words_fit(self):
        buttons = set()
        for path in sorted(cu.JAVA.rglob('*.java')):
            for name, _, _, _, _, temps, _ in cu.calls(path.read_text(encoding='utf-8', errors='replace')):
                if name in BUTTON_CALLS:
                    buttons.update(t.replace(cu.PT, '') for t in temps)
        long = [(k, self.ar[k]) for k in sorted(buttons - LONG_OK)
                if k in self.ar and k in self.es and width(self.ar[k]) > 14 and width(self.ar[k]) > 1.4 * width(self.es[k])]
        self.assertEqual(long, [])


@unittest.skipUnless(shutil.which('javac') and jar(), 'no JDK or android.jar')
class ArabicCode(unittest.TestCase):
    def test_names_counts_search_dates_and_direction(self):
        ui = ROOT / 'android/app/src/main/java/dev/peanuts/ui'
        srcs = [ui / f for f in ('Lang.java', 'ProgressWords.java', 'ArabicText.java', 'RussianText.java', 'Rtl.java', '../SafePrefs.java', '../PrefsXml.java', '../PrefsFiles.java', '../LogTags.java', 'SettingsSearch.java', 'SettingsHelp.java', 'SettingsSections.java', 'DeviceScreens.java')]
        srcs.append(ROOT / 'android/app/src/jvmtest/java/dev/peanuts/ui/ArabicJvmTest.java')
        with tempfile.TemporaryDirectory() as d:
            c = javarun.run(['javac', '-encoding', 'UTF-8', '-Xlint:-deprecation', '-cp', str(jar()), '-d', d, *map(str, srcs)], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stdout + c.stderr)
            r = javarun.run(['java', '-cp', d + os.pathsep + str(jar()), 'dev.peanuts.ui.ArabicJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')


if __name__ == '__main__':
    unittest.main()
