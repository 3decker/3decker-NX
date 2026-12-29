"""games_page.py: the download page's list of games holds every row of games.tsv once, with the version and no raw HTML from a name."""
import pathlib
import re
import subprocess
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
GAMES = HERE.parents[1] / 'android/app/src/main/assets/3decker-nx/games.tsv'


class GamesPage(unittest.TestCase):
    def page(self, src):
        with tempfile.TemporaryDirectory() as tmp:
            out = pathlib.Path(tmp) / 'games/index.html'
            r = subprocess.run([sys.executable, '-I', '-X', 'utf8', str(HERE / 'games_page.py'), str(src), '9.8.7', str(out)], capture_output=True, text=True, encoding='utf-8')
            self.assertEqual(r.returncode, 0, r.stderr)
            return out.read_text(encoding='utf-8')

    def test_every_game_of_the_app(self):
        rows = [x for x in GAMES.read_text(encoding='utf-8').splitlines() if x and not x.startswith('#')][1:]
        page = self.page(GAMES)
        self.assertEqual(len(re.findall(r'<tr data-c="[12]">', page)), len(rows))
        self.assertIn('9.8.7', page)

    def test_a_name_is_text(self):
        head = [x for x in GAMES.read_text(encoding='utf-8').splitlines() if x][:2]
        row = next(x for x in GAMES.read_text(encoding='utf-8').splitlines()[2:] if x and not x.startswith('#')).split('\t')
        row[2] = '<b>A & B</b>'
        with tempfile.TemporaryDirectory() as tmp:
            src = pathlib.Path(tmp) / 'games.tsv'; src.write_text('\n'.join(head + ['\t'.join(row)]) + '\n', encoding='utf-8', newline='\n')
            page = self.page(src)
        self.assertIn('&lt;b&gt;A &amp; B&lt;/b&gt;', page); self.assertNotIn('<b>A & B</b>', page)


if __name__ == '__main__':
    unittest.main()
