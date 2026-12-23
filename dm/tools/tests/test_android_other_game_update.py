"""3DECKER-NX (report #228): an update file of another game, picked for a build, stops the import with a message that names it. nximport.c writes "belongs to
another game: its file holds the update of <title ID>", Compressed.otherGame reads that text, BuildService throws its card message before the generic "The
import stopped.", and the message has its es and pt rows."""
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
C = REPO / 'dm/peanuts/import/nximport.c'
JAVA = REPO / 'android/app/src/main/java/dev/peanuts/build'
I18N = REPO / 'android/app/src/main/assets/3decker-nx/i18n'


class OtherGameUpdate(unittest.TestCase):
    def test_c_message(self):
        c = C.read_text(encoding='utf-8')
        self.assertIn('belongs to another game: its file holds the update of %016llx', c)
        i = c.index('belongs to another game')
        self.assertLess(i, c.index('"the update v%lld that was picked is not in the game\'s files"'), 'named before the generic failure')

    def test_java_reads_it(self):
        j = (JAVA / 'Compressed.java').read_text(encoding='utf-8')
        body = j[j.index('public static String otherGame('):j.index('public static String keys(')]
        self.assertIn('"its file holds the update of "', body)
        self.assertIn('k + %d' % len('its file holds the update of '), body)
        self.assertIn('"belongs to another game"', body)
        b = (JAVA / 'BuildService.java').read_text(encoding='utf-8')
        self.assertLess(b.index('Compressed.otherGame(why, name)'), b.index('new BuildListener.Failure("The import stopped."'))

    def test_translated(self):
        j = (JAVA / 'Compressed.java').read_text(encoding='utf-8')
        m = re.search(r'return "(The update file you picked is for another game \()" \+ tid \+ "(\), not )" \+ game \+ "(\. Pick[^"]*)";', j)
        self.assertIsNotNone(m)
        en = m.group(1) + '{}' + m.group(2) + '{}' + m.group(3)
        for lang in ('es', 'pt'):
            rows = dict(l.split('\t', 1) for l in (I18N / f'{lang}.tsv').read_text(encoding='utf-8').splitlines() if '\t' in l)
            self.assertIn(en, rows, lang)
            self.assertEqual(rows[en].count('{}'), 2, lang)


if __name__ == '__main__':
    unittest.main()
