"""Tests for tools/history/history.py: python -I -m unittest discover -s tools/history"""
import io
import pathlib
import sys
import tempfile
import types
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import history as H  # noqa: E402


def repo_with(tmp, games):
    """A repository with these profiles {title ID: name} (01... in dm/games, 04... in s2/dm/games)"""
    for g, name in games.items():
        d = tmp / ('dm/games' if g.startswith('01') else 's2/dm/games') / g
        d.mkdir(parents=True)
        (d / 'game.tsv').write_text(f'title_id\t{g}\nname\t{name}\n', encoding='utf-8', newline='')
    (tmp / 'changes').mkdir()
    return tmp


GAL, MKW = '010099C022B96000', '0400C3F00006E000'
GOOD = {'games': GAL, 'kind': 'estabilidad', 'status': 'en prueba', 'tier': 'todas',
        'es': 'Ya no se cierra en los niveles de agua.', 'pt': 'Não fecha mais nas fases de água.', 'en': 'No longer closes in the water levels.'}


class CheckFragment(unittest.TestCase):
    known = {GAL: ('Switch 1', 'Super Mario Galaxy'), MKW: ('Switch 2', 'Mario Kart World')}

    def errs(self, **change):
        f = dict(GOOD, **change)
        return H.check_fragment({k: v for k, v in f.items() if v is not None}, self.known)

    def test_good(self):
        self.assertEqual(self.errs(), ([], []))

    def test_unknown_game_and_bad_id(self):
        self.assertTrue(any('no profile' in e for e in self.errs(games='0100000000000001')[0]))
        self.assertTrue(any('not a title ID' in e for e in self.errs(games='galaxy')[0]))

    def test_whole_console_and_app(self):
        self.assertEqual(self.errs(games='*switch2', area='drivers')[0], [])
        self.assertEqual(self.errs(games='-', area='app')[0], [])
        self.assertTrue(self.errs(games='-', area='nada')[0])

    def test_allowed_values(self):
        self.assertTrue(self.errs(kind='bugfix')[0])
        self.assertTrue(self.errs(status='conocido')[0])
        self.assertEqual(self.errs(status='problema conocido')[0], [])
        self.assertEqual(self.errs(tier='gama baja, gama media')[0], [])
        self.assertTrue(self.errs(tier='baratos')[0])
        self.assertTrue(self.errs(tier='todas, gama alta')[0])
        self.assertTrue(self.errs(reports='#61 abc')[0])
        self.assertTrue(self.errs(es=None)[0])

    def test_other_apps_switches_hashes(self):
        for bad in ('Arreglo tomado de Peanuts.', 'Como en BananaNative.', 'Igual que en Cherry Native', 'Corre en Asterwake',
                    'carpetas de Eden', 'como en yuzu', 'de Polar', 'con DM_VK_ZOOM', 'commit c5ef4bd'):
            self.assertTrue(self.errs(es=bad)[0], bad)
        self.assertTrue(self.errs(en='Taken from Lichii')[0])
        self.assertTrue(self.errs(**{f'pt@{GAL}': 'veio do Sudachi'})[0])
        self.assertEqual(self.errs(es='Corre a 60 fps en Donkey Kong Bananza, versión 1.0.5.')[0], [])   # a game name, a version

    def test_warnings(self):
        e, w = self.errs(pt=None, es='Super Mario Galaxy ya no se cierra.')
        self.assertEqual(e, [])
        self.assertTrue(any('no pt' in x for x in w))
        self.assertTrue(any("game's name" in x for x in w))

    def test_per_game_text(self):
        self.assertEqual(self.errs(games=f'{GAL} {MKW}', **{f'es@{MKW}': 'Otro texto.'})[0], [])
        self.assertTrue(self.errs(**{f'es@{MKW}': 'Otro texto.'})[0])
        self.assertTrue(self.errs(**{'kind@x': 'y'})[0])


class Files(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.repo = repo_with(self.tmp, {GAL: 'Super Mario Galaxy', MKW: 'Mario Kart World'})
        self.ch = self.repo / 'changes'
        (self.ch / 'versions.tsv').write_text('1.5.5\t-\n1.5.3\t2026-12-20\n', encoding='utf-8', newline='')
        H.write_fragment(self.ch / '1.5.3' / 'galaxy-agua.tsv', dict(GOOD, reports='24 #35'))
        H.write_fragment(self.ch / 'next' / 'juegos.tsv', {'games': f'{GAL} {MKW}', 'kind': 'nuevo', 'status': 'en prueba', 'tier': 'gama alta',
                                                          'es': 'Perfil nuevo.', f'es@{MKW}': 'Perfil nuevo de Switch 2.', 'source': 'Peanuts 1234abcd'})

    def test_parse_and_order(self):
        frs = H.fragments(self.ch)
        self.assertEqual([(v, d, s) for v, d, s, p, f in frs], [('1.5.5', '-', 'juegos'), ('1.5.3', '2026-12-20', 'galaxy-agua')])
        with self.assertRaises(H.Bad):
            H.parse('games\tx\ngames\ty')
        with self.assertRaises(H.Bad):
            H.parse('no tab here')

    def test_rows_one_per_game(self):
        known = H.games(self.repo)
        rows = H.entries(H.fragments(self.ch), known)
        self.assertEqual(len(rows), 3)
        mkw = [r for r in rows if r['game'] == MKW][0]
        self.assertEqual((mkw['console'], mkw['es'], mkw['pt'], mkw['version']), ('Switch 2', 'Perfil nuevo de Switch 2.', 'Perfil nuevo de Switch 2.', '1.5.5'))
        gal = [r for r in rows if r['id'] == '1.5.3-galaxy-agua'][0]
        self.assertEqual((gal['reports'], gal['tier'], gal['rebuild']), ('24 35', 'todas', 'no'))

    def test_render(self):
        tsv, js = H.render(H.fragments(self.ch), H.games(self.repo), self.ch)
        lines = tsv.splitlines()
        self.assertTrue(lines[0].startswith('#'))
        self.assertEqual(lines[1].split('\t'), H.COLUMNS)
        self.assertNotIn('Peanuts', tsv)   # source is never written
        self.assertNotIn('Peanuts', js)
        self.assertIn('"Mario Kart World"', js)

    def test_notes(self):
        n = H.notes(H.fragments(self.ch), H.games(self.repo), '1.5.3')
        self.assertIn('- **Super Mario Galaxy:** Ya no se cierra en los niveles de agua. (reportes #24, #35) Sin probar todavía en un teléfono.', n)

    def test_notes_app(self):
        H.write_fragment(self.ch / 'next' / 'app.tsv', {'games': '-', 'area': 'app', 'kind': 'nuevo', 'status': 'mejorado', 'tier': 'todas', 'es': 'Algo nuevo en la app.'})
        n = H.notes(H.fragments(self.ch), H.games(self.repo), '1.5.5')
        self.assertIn('- Algo nuevo en la app.', n)

    def test_check_and_release(self):
        out = io.StringIO()
        self.assertEqual(H.check(self.ch, self.repo, out, generated=False), 0, out.getvalue())
        H.release('1.5.5', '2026-12-21', self.ch, out=out)
        self.assertFalse(list((self.ch / 'next').glob('*.tsv')))
        self.assertTrue((self.ch / '1.5.5' / 'juegos.tsv').is_file())
        self.assertEqual(H.versions(self.ch)[0], ('1.5.5', '2026-12-21'))
        with self.assertRaises(H.Bad):
            H.release('1.5.5', None, self.ch, out=out)

    def test_release_other_version_undated(self):
        out = io.StringIO()
        with self.assertRaises(H.Bad):   # next/ is 1.5.5's: releasing 1.5.4 must not take its fragments
            H.release('1.5.4', '2026-12-21', self.ch, out=out)
        self.assertTrue((self.ch / 'next' / 'juegos.tsv').is_file())
        self.assertEqual(H.versions(self.ch)[0], ('1.5.5', '-'))

    def test_the_version_after_the_next(self):
        """A change for the version after the next one waits in that version's folder; next/ and a release stay the next one's"""
        f = self.ch / 'versions.tsv'
        f.write_text('1.5.6\t-\n' + f.read_text(encoding='utf-8'), encoding='utf-8', newline='')
        H.write_fragment(self.ch / '1.5.6' / 'luego.tsv', GOOD)
        out = io.StringIO()
        self.assertEqual(H.check(self.ch, self.repo, out, generated=False), 0, out.getvalue())
        self.assertEqual([(v, s) for v, d, s, p, x in H.fragments(self.ch)][:2], [('1.5.6', 'luego'), ('1.5.5', 'juegos')])
        with self.assertRaises(H.Bad):
            H.release('1.5.6', '2026-12-21', self.ch, out=out)
        H.release('1.5.5', '2026-12-21', self.ch, out=out)
        self.assertEqual(H.versions(self.ch)[:2], [('1.5.6', '-'), ('1.5.5', '2026-12-21')])
        self.assertEqual([x.name for x in (self.ch / '1.5.6').glob('*.tsv')], ['luego.tsv'])
        self.assertEqual(H.next_version(self.ch), '1.5.6')
        f.write_text('1.5.8\t-\n1.5.7\t-\n' + f.read_text(encoding='utf-8'), encoding='utf-8', newline='')
        self.assertEqual(H.check(self.ch, self.repo, io.StringIO(), generated=False), 1)

    def test_check_fails(self):
        H.write_fragment(self.ch / 'next' / 'mal.tsv', dict(GOOD, es='De Asterwake.'))
        out = io.StringIO()
        self.assertEqual(H.check(self.ch, self.repo, out, generated=False), 1)
        self.assertIn('another app', out.getvalue())

    def test_new_non_interactive(self):
        a = types.SimpleNamespace(slug='mkw-fix', games=MKW, area=None, kind='arreglo', status='mejorado', tier='gama alta', driver='Turnip',
                                  reports='', es='Arranca más rápido.', pt='Inicia mais rápido.', en='Starts faster.', source=None, rebuild=False)
        out = io.StringIO()
        self.assertEqual(H.new(a, self.ch, self.repo, ask=lambda p: self.fail('asked: ' + p), out=out), 0, out.getvalue())
        f = H.parse((self.ch / 'next' / 'mkw-fix.tsv').read_text(encoding='utf-8'))
        self.assertEqual((f['games'], f['driver'], f['kind']), (MKW, 'Turnip', 'arreglo'))

    def test_new_asks_and_searches(self):
        a = types.SimpleNamespace(slug=None, games=None, area=None, kind=None, status=None, tier=None, driver=None, reports=None,
                                  es=None, pt=None, en=None, source=None, rebuild=False)
        answers = iter(['galaxy', '1', 'nada', 'gráficos', 'arreglado', 'todas', '', '', 'Se ve bien.', '', ''])
        out = io.StringIO()
        self.assertEqual(H.new(a, self.ch, self.repo, ask=lambda p: next(answers), out=out), 0, out.getvalue())
        made = (self.ch / 'next' / 'super-mario-galaxy-graficos.tsv')
        self.assertTrue(made.is_file(), out.getvalue())
        self.assertEqual(H.parse(made.read_text(encoding='utf-8'))['kind'], 'gráficos')


class RealData(unittest.TestCase):
    """The repository's own changes/ passes check and the APK's files are what build writes"""
    def test_repository(self):
        if not (H.CHANGES / 'versions.tsv').is_file():
            self.skipTest('no changes/')
        out = io.StringIO()
        self.assertEqual(H.check(out=out), 0, out.getvalue())


if __name__ == '__main__':
    unittest.main()
