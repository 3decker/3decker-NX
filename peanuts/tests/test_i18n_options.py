"""3DECKER-NX: every option of a game's profile (dm/games/<title ID>/game.tsv: the name and the text of its option rows, and of its option_group rows) has a row in each of the app's seven
language tables. Lang looks the whole text up, so an option without a row shows in English among translated ones: 36 options were so until 2.1.7. A new option, or a changed text, fails here
until es, pt, fr, id, ko, th and ar have it."""
import pathlib
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
I18N = ROOT / 'android/app/src/main/assets/3decker-nx/i18n'
LANGS = ('es', 'pt', 'fr', 'id', 'ko', 'th', 'ar', 'vi', 'ru')


def shown(games):
    """{text: the first title and option that shows it}"""
    out = {}
    for p in sorted(games.glob('*/game.tsv')):
        for line in p.read_text(encoding='utf-8').splitlines():
            c = line.split('\t')
            if c[0] in ('option', 'option_group'):
                for text in c[2:4]:
                    if text.strip(): out.setdefault(text.strip(), f'{p.parent.name} {c[1]}')
    return out


def table(lang):
    rows = (l.split('\t') for l in (I18N / f'{lang}.tsv').read_text(encoding='utf-8').splitlines() if l and not l.startswith('#'))
    return {r[0]: r[1] for r in rows if len(r) > 1}


def missing(texts, tables):
    return [f'{where}: no {lang} text for "{text}"' for text, where in texts.items() for lang, rows in tables.items() if not rows.get(text, '').strip()]


class OptionTexts(unittest.TestCase):
    def test_every_option_has_its_name_and_text_in_the_seven_languages(self):
        texts = shown(ROOT / 'dm/games')
        self.assertGreater(len(texts), 100)
        lacks = missing(texts, {l: table(l) for l in LANGS})
        self.assertEqual(lacks, [], 'add the rows to android/app/src/main/assets/3decker-nx/i18n/<language>.tsv:\n' + '\n'.join(lacks))

    def test_a_new_option_without_a_text_is_found(self):
        with tempfile.TemporaryDirectory() as d:
            g = pathlib.Path(d) / '0100000000000000'
            g.mkdir()
            (g / 'game.tsv').write_text('# a comment\noption\tDM_NEW\tNew fix\tWhat it does.\trestart\noption_group\tdraw\tDraw distance\tHow far.\n', encoding='utf-8')
            texts = shown(pathlib.Path(d))
        self.assertEqual(list(texts), ['New fix', 'What it does.', 'Draw distance', 'How far.'])
        full = {l: dict.fromkeys(texts, 'x') for l in LANGS}
        self.assertEqual(missing(texts, full), [])
        del full['th']['New fix']
        self.assertEqual(missing(texts, full), ['0100000000000000 DM_NEW: no th text for "New fix"'])


if __name__ == '__main__':
    unittest.main()
