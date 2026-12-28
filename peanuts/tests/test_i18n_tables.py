"""3DECKER-NX: the app's Spanish, Portuguese, Indonesian, Korean, Thai, French and Arabic tables (assets/3decker-nx/i18n/{es,pt,id,ko,th,fr,ar}.tsv) stay readable by Lang: one tab per row, no key twice
(the second would be dead), no empty translation, the same number of {} pieces on both sides (Lang fills them in order), and the texts the follow-up
popup, the report form and Delete all build at run time have a row in every table."""
import collections
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
I18N = ROOT / 'android/app/src/main/assets/3decker-nx/i18n'

# Texts made at run time (FollowUp, FeedbackFlow, ClearDataPage), which no layout scan sees
NEEDED = [
    'We need more information', 'The developer has a question about your report #{}:', 'Your answer (optional)',
    'Your answer is added to the public report on GitHub.', 'Write an answer or attach the log.',
    'Thank you! Your answer was added to report #{}.', 'Could not send it. It will be asked again at the next start.',
    'Works in another emulator?', 'Does it work in another emulator?', 'Yes, in another emulator', 'No, it does not work in another emulator either', 'I did not try',
    'Its version (for example 1.2.0)', 'fps there (optional)',
    'Your saves, {}.', 'Their backups, {}.', 'The builds in the app\'s storage, {}. Every game builds again.',
    'The saves of the other consoles too:', 'Back them up first: they are not in Backup saves.',
]


def rows(lang):
    out = []
    for n, line in enumerate((I18N / f'{lang}.tsv').read_text(encoding='utf-8').splitlines(), 1):
        if not line or line.startswith('#'):
            continue
        out.append((n, line))
    return out


class Tables(unittest.TestCase):
    def test_each_table_reads(self):
        for lang in ('es', 'pt', 'id', 'ko', 'th', 'fr', 'ar'):
            with self.subTest(lang=lang):
                keys = collections.Counter()
                for n, line in rows(lang):
                    self.assertIn('\t', line, f'{lang}.tsv:{n}: no tab')
                    k, v = line.split('\t', 1)
                    keys[k] += 1
                    self.assertTrue(v.strip(), f'{lang}.tsv:{n}: empty translation for {k!r}')
                    self.assertEqual(k.count('{}'), v.count('{}'), f'{lang}.tsv:{n}: {{}} pieces differ in {k!r}')
                self.assertEqual([k for k, c in keys.items() if c > 1], [], f'{lang}.tsv: keys twice')

    def test_run_time_texts_have_rows(self):
        for lang in ('es', 'pt', 'id', 'ko', 'th', 'fr', 'ar'):
            keys = {line.split('\t', 1)[0] for _, line in rows(lang)}
            with self.subTest(lang=lang):
                self.assertEqual([k for k in NEEDED if k not in keys], [])


if __name__ == '__main__':
    unittest.main()
