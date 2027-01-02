"""3DECKER-NX: the Russian table (assets/3decker-nx/i18n/ru.tsv) is whole: every text the Spanish table has, the same {} pieces, format marks, tags and line
breaks, no sentence left in English, only Russian letters in its words (no Latin look-alike), and button words short enough for their buttons. Warnings about saves keep
what they say: what is deleted, what stays and what cannot be undone. And what Lang does for it: the form of a counted word (RussianText), its dates, and a search."""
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
LONG_OK = {'Next start'}   # a heading, which has its own line
# What a warning about saves must still say: the English words, and one of the Russian ones
SAYS = [
    (r"can.t be undone|cannot be undone", r'нельзя отменить'),
    (r'\b[Uu]nsaved progress is lost', r'[Нн]есохранённый прогресс (?:будет )?потерян'),
    (r'\bbacked up first\b', r'[Сс]начала созда'),
    (r'[Nn]othing (?:is|was) deleted', r'[Нн]ичего не удал'),
    (r'No backup is deleted', r'Ни одна копия не удаляется'),
    (r'\b[Uu]ninstalling the app (?:can delete|deletes)', r'[Уу]даление (?:приложения )?(?:может их|удаляет)|если удалить приложение, они тоже будут удалены'),
    (r'[Yy]our (?:games and )?saves stay|[Yy]our saves and your games stay', r'(?s)сохранения.*ост[аё]'),
    (r'[Dd]elete', r'[Уу]дал'),
    (r'\b[Uu]ntested\b|[Nn]ot tested', r'(?s)[Нн]е.*провер|[Нн]икто.*провер'),
]


class Russian(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.es, cls.ru = cu.table('es'), cu.table('ru')

    def test_same_texts_as_spanish(self):
        self.assertEqual(sorted(set(self.es) - set(self.ru))[:20], [])

    def test_marks_and_line_breaks_kept(self):
        for k, v in self.ru.items():
            with self.subTest(key=k):
                self.assertEqual(sorted(MARKS.findall(k)), sorted(MARKS.findall(v)))
                self.assertEqual(k.count('\n'), v.count('\n'))
                self.assertEqual((k[:1] == ' ', k[-1:] == ' '), (v[:1] == ' ', v[-1:] == ' '))

    def test_nothing_empty_or_left_in_english(self):
        self.assertEqual([k for k, v in self.ru.items() if not v.strip()], [])
        left = [k.replace('\n', '\\n') for k, v in self.ru.items()
                if not re.search('[а-яё]', v) and re.search(r'\b(?:the|of|is|are|your|this|and|with|for|to)\b.*\b[a-z]{2,}\b', v)]
        self.assertEqual(left, [])

    def test_letters_are_russian(self):
        """A Latin letter inside a Cyrillic word looks right and is never found by a search; й and ё are one character each"""
        mixed = [v for v in self.ru.values() if re.search('[a-z][а-яё]|[а-яё][a-z]', v.replace('\\n', ' '))]
        self.assertEqual(mixed, [])
        self.assertEqual([k for k, v in self.ru.items() if unicodedata.normalize('NFC', v) != v], [])
        letters = {c for v in self.ru.values() for c in v if '\u0400' <= c <= '\u052f'}
        self.assertEqual(sorted(c for c in letters if not ('А' <= c <= 'я' or c in 'Ёё')), [])

    def test_button_words_fit(self):
        buttons = set()
        for path in sorted(cu.JAVA.rglob('*.java')):
            for name, _, _, _, _, temps, _ in cu.calls(path.read_text(encoding='utf-8', errors='replace')):
                if name in BUTTON_CALLS:
                    buttons.update(t.replace(cu.PT, '') for t in temps)
        long = [(k, self.ru[k]) for k in sorted(buttons - LONG_OK)
                if k in self.ru and k in self.es and len(self.ru[k]) > 14 and len(self.ru[k]) > 1.4 * len(self.es[k])]
        self.assertEqual(long, [])

    def test_a_question_does_not_say_it_is_done(self):
        """Ondevice's "Delete working files?" lists what goes under this heading before anything is deleted"""
        self.assertEqual(self.ru['Deleted:'], 'Будет удалено:')

    def test_save_warnings_say_the_same(self):
        for en, ru in SAYS:
            rows = [(k, v) for k, v in self.ru.items() if re.search(en, k)]
            self.assertTrue(rows, en)
            self.assertEqual([(k, v) for k, v in rows if not re.search(ru, v)], [], en)


class RussianCode(unittest.TestCase):
    @unittest.skipUnless(shutil.which('javac') and jar(), 'no JDK or android.jar')
    def test_counts_dates_and_search(self):
        ui = ROOT / 'android/app/src/main/java/dev/peanuts/ui'
        srcs = [ui / f for f in ('Lang.java', 'ProgressWords.java', 'ArabicText.java', 'RussianText.java', 'Rtl.java')] + [ROOT / 'android/app/src/jvmtest/java/dev/peanuts/ui/RussianJvmTest.java']
        with tempfile.TemporaryDirectory() as d:
            c = javarun.run(['javac', '-encoding', 'UTF-8', '-Xlint:-deprecation', '-cp', str(jar()), '-d', d, *map(str, srcs)], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stdout + c.stderr)
            r = javarun.run(['java', '-cp', d + os.pathsep + str(jar()), 'dev.peanuts.ui.RussianJvmTest', str(cu.I18N / 'ru.tsv')], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
