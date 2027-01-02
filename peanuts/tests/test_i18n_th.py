"""3DECKER-NX: the Thai table (assets/3decker-nx/i18n/th.tsv) is whole: every text the Spanish table has, the same {} pieces, format marks, tags and line
breaks, no row left in English unless it is a name or a word Thai players use as it is, no ครับ/ค่ะ, no Thai digits, and button words short enough for their
buttons. And dates and numbers stay Gregorian and Arabic on a Thai phone (ThaiDatesJvmTest)."""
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
# Longer than the Spanish on screen and still the plain way to say it
LONG_OK = set()


def width(s):
    # Thai vowels and tone marks above or below a letter take no width
    return sum(0 if unicodedata.category(c) == 'Mn' else 2 if unicodedata.east_asian_width(c) in 'WF' else 1 for c in s)


class Thai(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.es, cls.th = cu.table('es'), cu.table('th')

    def test_same_texts_as_spanish(self):
        self.assertEqual(sorted(set(self.es) - set(self.th))[:20], [])

    def test_marks_and_line_breaks_kept(self):
        for k, v in self.th.items():
            with self.subTest(key=k):
                self.assertEqual(sorted(MARKS.findall(k)), sorted(MARKS.findall(v)))
                self.assertEqual([m for m in MARKS.findall(k) if m == '{}' or m[0] != '{'], [m for m in MARKS.findall(v) if m == '{}' or m[0] != '{'])
                self.assertEqual(k.count('\n'), v.count('\n'))
                self.assertEqual((k[:1] == ' ', k[-1:] == ' '), (v[:1] == ' ', v[-1:] == ' '))

    def test_nothing_empty_or_left_in_english(self):
        self.assertEqual([k for k, v in self.th.items() if not v.strip()], [])
        sentences = [k.replace('\n', '\\n') for k, v in self.th.items()
                     if not re.search('[\u0e00-\u0e7f]', v) and re.search(r'\b[a-z]{2,} [a-z]{2,} [a-z]{2,}\b', v)]
        self.assertEqual(sentences, [])

    def test_no_gendered_politeness_and_no_thai_digits(self):
        self.assertEqual([v for v in self.th.values() if re.search('ครับ|ค่ะ|[\u0e50-\u0e59]', v)], [])

    def test_button_words_fit(self):
        buttons = set()
        for path in sorted(cu.JAVA.rglob('*.java')):
            for name, _, _, _, _, temps, _ in cu.calls(path.read_text(encoding='utf-8', errors='replace')):
                if name in BUTTON_CALLS:
                    buttons.update(t.replace(cu.PT, '') for t in temps)
        long = [(k, self.th[k]) for k in sorted(buttons - LONG_OK)
                if k in self.th and k in self.es and width(self.th[k]) > 14 and width(self.th[k]) > 1.4 * width(self.es[k])]
        self.assertEqual(long, [])


@unittest.skipUnless(shutil.which('javac') and jar(), 'no JDK or android.jar')
class ThaiDates(unittest.TestCase):
    def test_gregorian_year_and_arabic_digits(self):
        ui = ROOT / 'android/app/src/main/java/dev/peanuts/ui'
        srcs = [ui / 'Lang.java', ui / 'ProgressWords.java', ui / 'ArabicText.java', ui / 'RussianText.java', ui / 'Rtl.java', *(ui / f for f in ('../SafePrefs.java', '../PrefsXml.java', '../PrefsFiles.java', '../LogTags.java')), ROOT / 'android/app/src/jvmtest/java/dev/peanuts/ui/ThaiDatesJvmTest.java']
        with tempfile.TemporaryDirectory() as d:
            c = javarun.run(['javac', '-encoding', 'UTF-8', '-Xlint:-deprecation', '-cp', str(jar()), '-d', d, *map(str, srcs)], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stdout + c.stderr)
            r = javarun.run(['java', '-cp', d + os.pathsep + str(jar()), 'dev.peanuts.ui.ThaiDatesJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')


if __name__ == '__main__':
    unittest.main()
