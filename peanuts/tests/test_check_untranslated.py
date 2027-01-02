"""3DECKER-NX: tools/i18n/check_untranslated.py, the scan for English UI texts with no row in es.tsv / pt.tsv: what it reads as a UI text, how it joins a
text made from parts into a {} template, how it matches the tables the way dev.peanuts.ui.Lang does, and the baseline that fails only on a new text."""
import contextlib
import importlib.util
import io
import pathlib
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location('check_untranslated', ROOT / 'tools/i18n/check_untranslated.py')
cu = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cu)

JAVA = r'''
package x;
class Page {
    void show(android.content.Context c, String name, int n) {
        t.setText("Download " + name);
        t.setText("Not in any table");
        new Sheet(c).setTitle("Known title").setMessage(name + " is ready to play.");
        Log.w("tag", "This is a log line, never shown to a player");
        Toasts.makeText(c, Lang.spanish(c) ? "Hola " + name : "Hello " + name, 0).show();
        PUi.button(c, n == 1 ? "1 game" : n + " games", null);
        String s = "Some sentence the code keeps in a field for later";
        t.setText("Label: half an English sentence");
        Lang.pick(c, "Only Portuguese missing", "Solo falta el portugués");
        Lang.pick(c, "Given in three languages", "Dado en tres idiomas", "Dado em três línguas");
    }
}
'''

ES = 'Download {}\tDescargar {}\nKnown title\tTítulo conocido\n{} is ready to play.\t{} está listo para jugar.\n1 game\t1 juego\n{} games\t{} juegos\nLabel\tEtiqueta\nOnly Portuguese missing\tSolo falta el portugués\n'
PT = 'Download {}\tBaixar {}\nKnown title\tTítulo conhecido\n1 game\t1 jogo\n{} games\t{} jogos\nLabel\tRótulo\nHello {}\tOlá {}\n'


class Scan(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = pathlib.Path(self.tmp.name)
        self.java = base / 'java'
        (self.java / 'x').mkdir(parents=True)
        (self.java / 'x/Page.java').write_text(JAVA, encoding='utf-8', newline='')
        self.i18n = base / 'i18n'
        self.i18n.mkdir()
        (self.i18n / 'es.tsv').write_text(ES, encoding='utf-8', newline='')
        (self.i18n / 'pt.tsv').write_text(PT, encoding='utf-8', newline='')
        (self.i18n / 'id.tsv').write_text(PT, encoding='utf-8', newline='')   # the same keys: Indonesian has its own table
        (self.i18n / 'ko.tsv').write_text(PT, encoding='utf-8', newline='')   # and Korean
        (self.i18n / 'th.tsv').write_text(PT, encoding='utf-8', newline='')   # and Thai
        (self.i18n / 'fr.tsv').write_text(PT, encoding='utf-8', newline='')   # and French
        (self.i18n / 'ar.tsv').write_text(PT, encoding='utf-8', newline='')   # and Arabic
        (self.i18n / 'vi.tsv').write_text(PT, encoding='utf-8', newline='')   # and Vietnamese
        (self.i18n / 'ru.tsv').write_text(PT, encoding='utf-8', newline='')   # and Russian

    def tearDown(self):
        self.tmp.cleanup()

    def found(self):
        tables = {lang: cu.Matcher(cu.table(lang, self.i18n)) for lang in cu.LANGS}
        return {(lang, t) for _, lang, t, _ in cu.scan(self.java, tables)}

    def test_missing_rows_are_reported_per_language(self):
        f = self.found()
        self.assertIn(('es', 'Not in any table'), f)
        self.assertIn(('pt', 'Not in any table'), f)
        self.assertIn(('pt', '{} is ready to play.'), f)        # a {} template, as Lang matches it
        self.assertNotIn(('es', '{} is ready to play.'), f)
        self.assertIn(('pt', 'Some sentence the code keeps in a field for later'), f)   # a sentence outside a UI call

    def test_rows_and_patterns_cover(self):
        f = self.found()
        for lang in cu.LANGS:
            self.assertNotIn((lang, 'Download {}'), f)              # "Download " + name matches the {} row
            self.assertNotIn((lang, 'Known title'), f)
            self.assertNotIn((lang, '1 game'), f)                   # both sides of a ternary
            self.assertNotIn((lang, '{} games'), f)

    def test_a_settings_rows_value_and_a_text_that_starts_with_a(self):
        """"A .zip or a pack folder" was in no table and nothing said so: a row's value() is a text on the screen, and a sentence may start with "A" """
        (self.java / 'x/Row.java').write_text('class Row { void f() { list.add(new Ui.Setting(a, "x", "Known title", null).value("A .zip or a pack folder").view);'
                                              ' list.add(new Ui.Setting(a, "x", "Known title", null).value("From " + name).view); String s = "A game is running now"; } }', encoding='utf-8', newline='')
        f = self.found()
        for lang in cu.LANGS:
            for text in ('A .zip or a pack folder', 'From {}', 'A game is running now'):
                self.assertIn((lang, text), f)

    def test_not_ui_or_code_spanish(self):
        texts = {t for _, t in self.found()}
        self.assertNotIn('This is a log line, never shown to a player', texts)
        self.assertNotIn('Hola {}', texts)                          # the Spanish branch of Lang.spanish(c) ? … : …
        self.assertNotIn('Solo falta el portugués', texts)

    def test_the_list_of_log_lines_is_not_read(self):
        text = 'The game plays with the shaders in its pack. This app version can make better ones.'
        src = 'final class L { static final String[] A = { "%s", }; }' % text
        (self.java / 'x/NewLines.java').write_text(src, encoding='utf-8', newline='')
        self.assertNotIn(text, {t for _, t in self.found()})
        (self.java / 'x/Other.java').write_text(src, encoding='utf-8', newline='')   # the same text anywhere else still counts
        self.assertIn(text, {t for _, t in self.found()})

    def test_spanish_given_by_the_code_needs_only_portuguese(self):
        f = self.found()
        self.assertNotIn(('es', 'Hello {}'), f)                     # the code has the Spanish
        self.assertNotIn(('pt', 'Hello {}'), f)                     # pt.tsv has the row
        self.assertIn(('pt', 'Only Portuguese missing'), f)         # Lang.pick(c, en, es): Portuguese from the table
        self.assertNotIn(('es', 'Only Portuguese missing'), f)

    def test_texts_given_in_three_languages_need_only_indonesian_korean_thai_french_arabic_vietnamese_and_russian(self):
        f = self.found()
        self.assertIn(('id', 'Given in three languages'), f)
        self.assertIn(('ko', 'Given in three languages'), f)
        self.assertIn(('th', 'Given in three languages'), f)
        self.assertIn(('fr', 'Given in three languages'), f)
        self.assertIn(('ar', 'Given in three languages'), f)
        self.assertIn(('vi', 'Given in three languages'), f)
        self.assertIn(('ru', 'Given in three languages'), f)
        self.assertNotIn(('es', 'Given in three languages'), f)
        self.assertNotIn(('pt', 'Given in three languages'), f)

    def test_half_translated_line_is_reported(self):
        self.assertIn(('es', 'Label: half an English sentence'), self.found())

    def test_baseline_fails_only_on_new_texts(self):
        base = pathlib.Path(self.tmp.name) / 'baseline.tsv'
        args = ['--java', str(self.java), '--i18n', str(self.i18n), '--baseline', str(base)]
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(cu.main(args), 0)                      # written the first time
            self.assertTrue(base.exists())
            self.assertEqual(cu.main(args), 0)                      # nothing new
            src = (self.java / 'x/Page.java').read_text(encoding='utf-8')
            (self.java / 'x/Page.java').write_text(src.replace('"Not in any table"', '"A brand new text"'), encoding='utf-8', newline='')
            self.assertEqual(cu.main(args), 1)                      # a new untranslated text fails
            self.assertEqual(cu.main(args + ['--update']), 0)
            self.assertEqual(cu.main(args), 0)

    def test_templates_join_parts(self):
        toks = list(cu.tokens('"A " + n + " of " + (big ? "many" : "few") + "."'))
        self.assertEqual(sorted(cu.templates(toks)), ['A {} of few.', 'A {} of many.'])


if __name__ == '__main__':
    unittest.main()
