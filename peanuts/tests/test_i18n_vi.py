"""3DECKER-NX: the Vietnamese table (assets/3decker-nx/i18n/vi.tsv) is whole: every text the Spanish table has, the same {} pieces, format marks, tags and line
breaks, no sentence left in English, each letter as one character of the phone's own font (never a letter and a loose accent, which some keyboards and fonts draw
apart), and button words short enough for their buttons. Warnings about saves keep what they say: what is deleted, what stays and what cannot be undone. And what
Lang does for it: one form for one and many, its dates, and a search typed without accents."""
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
LONG_OK = set()
# What a warning about saves must still say: the English words, and one of the Vietnamese ones
SAYS = [
    (r"can.t be undone|cannot be undone", r'[Kk]hông thể hoàn tác'),
    (r'\b[Uu]nsaved progress is lost', r'chưa lưu (?:sẽ|đã) mất'),
    (r'\bbacked up first\b', r'sao lưu trước'),
    (r'[Nn]othing (?:is|was) deleted', r'[Kk]hông có gì bị xóa'),
    (r'No backup is deleted', r'Không bản sao lưu nào bị xóa'),
    (r'\b[Uu]ninstalling the app (?:can delete|deletes)', r'[Gg]ỡ cài đặt app (?:có thể|sẽ) xóa'),
    (r'[Yy]our (?:games and )?saves stay|[Yy]our saves and your games stay', r'[Bb]ản lưu.*vẫn (?:còn|ở)'),
    (r'[Dd]elete', r'[Xx]óa'),
    (r'\buntested\b|[Nn]ot tested', r'[Cc]hưa .*thử|[Cc]hưa ai thử'),
]


class Vietnamese(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.es, cls.vi = cu.table('es'), cu.table('vi')

    def test_same_texts_as_spanish(self):
        self.assertEqual(sorted(set(self.es) - set(self.vi))[:20], [])

    def test_marks_and_line_breaks_kept(self):
        for k, v in self.vi.items():
            with self.subTest(key=k):
                self.assertEqual(sorted(MARKS.findall(k)), sorted(MARKS.findall(v)))
                self.assertEqual(k.count('\n'), v.count('\n'))
                self.assertEqual((k[:1] == ' ', k[-1:] == ' '), (v[:1] == ' ', v[-1:] == ' '))

    def test_nothing_empty_or_left_in_english(self):
        self.assertEqual([k for k, v in self.vi.items() if not v.strip()], [])
        left = [k.replace('\n', '\\n') for k, v in self.vi.items()
                if not re.search('[^\x00-\xbf]', v) and re.search(r'\b(?:the|of|is|are|your|this|and|with|for|to)\b.*\b[a-z]{2,}\b', v)]
        self.assertEqual(left, [])

    def test_letters_are_whole(self):
        """Roboto, which Android draws the app with, has every Vietnamese letter as one character (Latin-1, Latin Extended-A and -B, Latin Extended Additional)"""
        self.assertEqual([k for k, v in self.vi.items() if unicodedata.normalize('NFC', v) != v], [])
        letters = {c for v in self.vi.values() for c in v if c.isalpha() and ord(c) > 127}
        self.assertEqual(sorted(c for c in letters if not ('\u00c0' <= c <= '\u01b0' or '\u1ea0' <= c <= '\u1ef9')), [])

    def test_button_words_fit(self):
        buttons = set()
        for path in sorted(cu.JAVA.rglob('*.java')):
            for name, _, _, _, _, temps, _ in cu.calls(path.read_text(encoding='utf-8', errors='replace')):
                if name in BUTTON_CALLS:
                    buttons.update(t.replace(cu.PT, '') for t in temps)
        long = [(k, self.vi[k]) for k in sorted(buttons - LONG_OK)
                if k in self.vi and k in self.es and len(self.vi[k]) > 14 and len(self.vi[k]) > 1.4 * len(self.es[k])]
        self.assertEqual(long, [])

    def test_save_warnings_say_the_same(self):
        for en, vi in SAYS:
            rows = [(k, v) for k, v in self.vi.items() if re.search(en, k)]
            self.assertTrue(rows, en)
            self.assertEqual([(k, v) for k, v in rows if not re.search(vi, v)], [], en)


class VietnameseCode(unittest.TestCase):
    @unittest.skipUnless(shutil.which('javac') and jar(), 'no JDK or android.jar')
    def test_dates_and_search(self):
        ui = ROOT / 'android/app/src/main/java/dev/peanuts/ui'
        srcs = [ui / f for f in ('Lang.java', 'ProgressWords.java', 'ArabicText.java', 'RussianText.java', 'Rtl.java', '../SafePrefs.java', '../PrefsXml.java', '../PrefsFiles.java', '../LogTags.java')] + [ROOT / 'android/app/src/jvmtest/java/dev/peanuts/ui/VietnameseJvmTest.java']
        with tempfile.TemporaryDirectory() as d:
            c = javarun.run(['javac', '-encoding', 'UTF-8', '-Xlint:-deprecation', '-cp', str(jar()), '-d', d, *map(str, srcs)], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stdout + c.stderr)
            r = javarun.run(['java', '-cp', d + os.pathsep + str(jar()), 'dev.peanuts.ui.VietnameseJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
