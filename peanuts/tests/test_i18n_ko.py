"""3DECKER-NX: the Korean table (assets/3decker-nx/i18n/ko.tsv) is whole: every text the Spanish table has, the same {} pieces, format marks, tags and line
breaks, no row left in English unless it is a name or a word Korean players use as it is, no particle after a value that fits only some words ("{}을(를)", never
"{}을"), and button words short enough for their buttons (a Hangul letter is about twice as wide as a Latin one)."""
import pathlib
import re
import sys
import unicodedata
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/i18n'))
import check_untranslated as cu   # noqa: E402

BUTTON_CALLS = ('setPositiveButton', 'setNegativeButton', 'setNeutralButton', 'button', 'iconButton', 'chip', 'action')
MARKS = re.compile(r'%(?:\d\$)?[sdf]|%%|</?[a-zA-Z][^>]*>|\{[a-z]+\}|\{\}')
BARE_PARTICLE = re.compile(r'(\{[a-z]*\}|%(?:\d\$)?[sd])(을|를|은|는|이|가|와|과|으로|로|이에요|예요)(?![가-힣(])')
# Longer than the Spanish on screen and still the plain way to say it
LONG_OK = set()


def width(s):
    return sum(2 if unicodedata.east_asian_width(c) in 'WF' else 1 for c in s)


class Korean(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.es, cls.ko = cu.table('es'), cu.table('ko')

    def test_same_texts_as_spanish(self):
        self.assertEqual(sorted(set(self.es) - set(self.ko))[:20], [])

    def test_marks_and_line_breaks_kept(self):
        for k, v in self.ko.items():
            with self.subTest(key=k):
                self.assertEqual(sorted(MARKS.findall(k)), sorted(MARKS.findall(v)))
                self.assertEqual([m for m in MARKS.findall(k) if m == '{}' or m[0] != '{'], [m for m in MARKS.findall(v) if m == '{}' or m[0] != '{'])
                self.assertEqual(k.count('\n'), v.count('\n'))
                self.assertEqual((k[:1] == ' ', k[-1:] == ' '), (v[:1] == ' ', v[-1:] == ' '))

    def test_nothing_empty_or_left_in_english(self):
        self.assertEqual([k for k, v in self.ko.items() if not v.strip()], [])
        sentences = [k.replace('\n', '\\n') for k, v in self.ko.items()
                     if not re.search('[가-힣]', v) and re.search(r'\b[a-z]{2,} [a-z]{2,} [a-z]{2,}\b', v)]
        self.assertEqual(sentences, [])

    def test_particles_fit_any_word(self):
        self.assertEqual([v for v in self.ko.values() if BARE_PARTICLE.search(v)], [])

    def test_button_words_fit(self):
        buttons = set()
        for path in sorted(cu.JAVA.rglob('*.java')):
            for name, _, _, _, _, temps, _ in cu.calls(path.read_text(encoding='utf-8', errors='replace')):
                if name in BUTTON_CALLS:
                    buttons.update(t.replace(cu.PT, '') for t in temps)
        long = [(k, self.ko[k]) for k in sorted(buttons - LONG_OK)
                if k in self.ko and k in self.es and width(self.ko[k]) > 14 and width(self.ko[k]) > 1.4 * width(self.es[k])]
        self.assertEqual(long, [])


if __name__ == '__main__':
    unittest.main()
