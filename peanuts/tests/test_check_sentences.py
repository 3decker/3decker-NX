"""3DECKER-NX: tools/i18n/check_sentences.py: an English sentence a player can read must have its row in the seven tables. The app's own code passes, a new
sentence with no row fails, and a log line or an exception with its reason does not."""
import importlib.util
import pathlib
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location('check_sentences', ROOT / 'tools/i18n/check_sentences.py')
cs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cs)

JAVA = r'''
package x;
class Work {
    void run(String name, int n, boolean kept) throws Exception {
        if (n == 0) throw new Failure("The game files of " + name + " are incomplete. Dump the game again.");
        if (n == 1) throw new Failure(String.format("There are %d files left to read.", n));
        if (n == 2) throw new Failure(name + " stopped." + (kept ? " Tap the card to go on." : ""));
        Log.w("tag", "This line is only for the log and nobody sees it.");
        String code = "romfs/data/table.bin";
    }
}
'''
ROWS = ('The game files of {} are incomplete. Dump the game again.', 'There are {} files left to read.', '{} stopped.', 'Tap the card to go on.')


class Sentences(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = pathlib.Path(tmp.name)
        for d in ('java/x', 'i18n', 'games/some-game'):
            (self.base / d).mkdir(parents=True)
        self.java(JAVA)
        self.tables(ROWS)

    def java(self, text):
        (self.base / 'java/x/Work.java').write_text(text, encoding='utf-8', newline='')

    def tables(self, rows, without=()):
        for lang in cs.cu.LANGS:
            (self.base / f'i18n/{lang}.tsv').write_text(''.join(f'{r}\t{lang} {r}\n' for r in rows if (lang, r) not in without), encoding='utf-8', newline='')

    def check(self, known=None):
        return cs.check(cs.scan([self.base / 'java'], self.base / 'games', self.base / 'i18n'), known or {})

    def test_the_app_has_every_row(self):
        missing, idle = cs.check(cs.scan(), cs.exceptions())
        self.assertEqual(missing, [], 'add their rows to the seven tables, or to tools/i18n/sentences_not_shown.tsv when no player reads them')
        self.assertEqual(idle, [], 'take these out of tools/i18n/sentences_not_shown.tsv')

    def test_sentences_with_rows_pass(self):
        self.assertEqual(self.check(), ([], []))

    def test_a_new_sentence_fails_and_says_where(self):
        self.java(JAVA.replace('String code', 'throw new Failure("This one is new and has no row."); String code'))
        missing, _ = self.check()
        self.assertEqual(len(missing), 1)
        self.assertRegex(missing[0], r'^Work\.java:9\t')
        self.assertTrue(missing[0].endswith('\tThis one is new and has no row.'))
        for lang in cs.cu.LANGS:
            self.assertIn(lang, missing[0].split('\t')[1].split())

    def test_one_language_without_its_row_fails(self):
        self.tables(ROWS, without={('ko', ROWS[1])})
        self.assertEqual([m.split('\t')[1:] for m in self.check()[0]], [['ko', ROWS[1]]])

    def test_a_short_sentence_added_while_it_runs_counts(self):
        self.tables([r for r in ROWS if r != 'Tap the card to go on.'])
        self.assertEqual([m.split('\t')[2] for m in self.check()[0]], ['Tap the card to go on.'])

    def test_the_note_of_a_game(self):
        (self.base / 'games/some-game/game.tsv').write_text('name\tSome Game\nscreen_mode\thandheld\tThis game needs the handheld mode.\n', encoding='utf-8', newline='')
        self.assertEqual([m.split('\t')[2] for m in self.check()[0]], ['This game needs the handheld mode.'])

    def test_a_list_to_pick_from_is_read_by_the_line(self):
        """A label joined from pieces, also from a variable and from another class: each line needs its row, and a loose row is none"""
        (self.base / 'java/x/Kept.java').write_text("""package x;
class Kept { static String when(String n) { return n + (n.isEmpty() ? " (made before a restore)" : ""); }
    static String unused(String n) { return n + " of nobody"; } }""", encoding='utf-8', newline='')
        self.java(JAVA.replace('String code', """String from = name + "\\nfrom " + name;
        String[] labels = new String[n];
        for (int i = 0; i < n; i++) labels[i] = Kept.when(name) + "\\n" + n + " files, " + name + from;
        new Sheet().setItems(labels, null);
        String code"""))
        rows = [*ROWS, '{} (made before a restore)', '{} files, {}', 'from {}']
        self.tables([*ROWS, '{} {}', '{} files, {} and more'])
        self.assertEqual(sorted(m.split('\t')[2] for m in self.check()[0]), sorted(rows[len(ROWS):]))
        self.tables(rows)
        self.assertEqual(self.check(), ([], []))

    def test_exceptions_and_the_ones_not_needed(self):
        self.tables(ROWS[1:])
        both = {('Work.java', 'The game files of {} are incomplete.'): 'why', ('Work.java', 'Dump the game again.'): 'why'}
        self.assertEqual(self.check(both), ([], []))
        self.assertEqual(self.check({('Work.java', '*'): 'why'}), ([], []))
        self.assertEqual(self.check({**both, ('Work.java', 'A sentence that is gone.'): 'why'}), ([], ['Work.java\tA sentence that is gone.']))

    def test_an_exception_says_why(self):
        f = self.base / 'e.tsv'
        f.write_text('Work.java\t*\t\n', encoding='utf-8', newline='')
        with self.assertRaises(ValueError):
            cs.exceptions(f)


if __name__ == '__main__':
    unittest.main()
