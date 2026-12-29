"""The compatible games list (Settings › Help › Does my game work?: GameFinder, CompatList): games.tsv is made from the shipped profiles
(tools/compat/games_list.py) and must list every one; community.tsv is the players' reports (tools/compat/community.py) and keeps only what the app
filled in. The pure-Java part runs on the JVM (skipped without a JDK); the wiring and the release step are read from the source."""
import json
import pathlib
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))   # python -I (release.ps1) leaves the script folder out
import javarun  # noqa: E402

REPO = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'tools/compat'))
import community  # noqa: E402
import games_list  # noqa: E402

J = REPO / 'android/app/src/main/java/dev/nxnative/android'
ASSETS = REPO / 'android/app/src/main/assets/3decker-nx'
TEST = REPO / 'android/app/src/jvmtest/java/dev/nxnative/android/CompatListJvmTest.java'


def box(**kv):
    return '### Report data\n\n```text\nformat: 1\n' + ''.join(f'{k}: {v}\n' for k, v in kv.items()) + '```\n\n### What happened?\n\nsecret words'


def issue(n, labels=('works',), state_reason=None, **kv):
    return {'number': n, 'html_url': f'https://x/{n}', 'created_at': '2026-12-20T00:00:00Z', 'labels': [{'name': l} for l in labels],
            'state_reason': state_reason, 'body': box(**kv), 'user': {'login': 'someone'}}


class GamesList(unittest.TestCase):
    def test_every_shipped_profile_is_listed(self):   # a profile added to nxGames without a new games.tsv fails here (and release.ps1's check)
        listed = {l.split('\t', 1)[0] for l in (ASSETS / 'games.tsv').read_text(encoding='utf-8').splitlines()}
        for console, props, root in games_list.CONSOLES:
            for g in games_list.shipped(REPO, props):
                if (REPO / root / g / 'game.tsv').is_file():
                    self.assertIn(g, listed, f'{console} {g} is not in games.tsv: python -I tools/compat/games_list.py build')

    def test_up_to_date(self):
        self.assertEqual((ASSETS / 'games.tsv').read_text(encoding='utf-8'), games_list.render(games_list.games()),
                         'games.tsv differs from the profiles: python -I tools/compat/games_list.py build')

    def test_rows(self):
        rows = games_list.games()
        self.assertTrue(any(r['console'] == 'Switch 2' for r in rows))
        for r in rows:
            self.assertIn(r['status'], games_list.STATUSES, r)
            self.assertNotIn('\t', r['name'])
            self.assertRegex(r['added'], r'^(\d+\.\d+\.\d+|1\.4\.0-)$', f'{r}: python -I tools/compat/added.py next X.Y.Z')

    def test_status_order(self):   # tested beats everything; the README mark before a bare profile
        with tempfile.TemporaryDirectory() as t:
            d = pathlib.Path(t, '0100AAAA00010000')
            d.mkdir()
            (d / 'game.tsv').write_text('name\tSome Game\nbuild\tv0\t1.0.0\tmain=x\n', encoding='utf-8')
            (d / 'README.md').write_text('It has never been run on Android.\n', encoding='utf-8')
            self.assertEqual(games_list.status(d, set(), {}), ('untested', 'readme'))
            (d / 'readiness.tsv').write_text('status\tbring-up\n', encoding='utf-8')
            self.assertEqual(games_list.status(d, set(), {}), ('experimental', 'bring-up'))
            hist = {'0100AAAA00010000': [('1.7.0', 'arreglo', 'en prueba', '-')]}
            self.assertEqual(games_list.status(d, set(), hist), ('experimental', 'bring-up'))   # a change not run yet does not set the game's status
            hist['0100AAAA00010000'].append(('1.4.3', 'nuevo', 'mejorado', '-'))
            self.assertEqual(games_list.status(d, set(), hist), ('tested', 'history'))   # nor lower an earlier run on a phone
            self.assertEqual(games_list.status(d, {'some game'}, hist), ('tested', 'team'))
            self.assertEqual(games_list.versions(d / 'game.tsv'), ['1.0.0'])


class Community(unittest.TestCase):
    def test_table(self):
        issues = [
            issue(1, category='works', rating=5, game='Game A (0100AAAA00010000)', app='3decker-NX 1.6.3 standard', gpu='Adreno 740', device='AYN Thor',
                  fps_avg='50', driver='Turnip (@maker)', settings='x = 1'),
            issue(2, category='works', rating=4, game='Game A (0100AAAA00010000)', app='3decker-NX 1.5.0 mali', gpu='Mali-G68', device='Phone 2', fps_avg='40'),
            issue(3, labels=('crash',), category='crash', game='Game A (0100AAAA00010000)', app='3decker-NX 1.6.4 standard'),
            issue(4, labels=('works', 'duplicate'), category='works', game='Game A (0100AAAA00010000)'),
            issue(5, state_reason='not_planned', category='works', game='Game A (0100AAAA00010000)'),
            issue(6, category='works', game='Test (0000000000000000)'),
            issue(7, labels=('otro-emulador',), category='other_emu', result='works', game='game b', console='Switch 2'),
            issue(8, category='works', game='Cube Game', console='GameCube', app='3decker-NX 1.6.2'),
            issue(9, category='crash', game='Anything'),
        ]
        rows = community.table(community.reports(issues), {'game b': '0400BBBB00020000'})
        by = {r['id'] if r['id'] != '-' else r['name']: r for r in rows}
        a = by['0100AAAA00010000']
        self.assertEqual((a['works'], a['fails'], a['stars'], a['fps'], a['last']), (2, 1, '4.5', '45', '1.6.3'))
        self.assertEqual(a['gpus'], 'Adreno 740, Mali-G68')
        self.assertEqual(by['0400BBBB00020000']['other_works'], 1)   # a name without an ID that is a profile's name gets its ID
        self.assertEqual(by['Cube Game']['console'], 'GameCube')
        self.assertNotIn('Anything', by)   # no ID and no console
        text = community.render(rows, '2026-12-22')
        for never in ('@maker', 'x = 1', 'secret', 'someone'):
            self.assertNotIn(never, text)
        self.assertTrue(text.startswith('# 3decker-NX: what players report'))   # CompatList.COMMUNITY_MARK
        self.assertIn('\t'.join(community.COLUMNS), text)

    def test_snapshot_shipped(self):
        text = (ASSETS / 'community.tsv').read_text(encoding='utf-8')
        self.assertTrue(text.startswith('# 3decker-NX: what players report'))
        self.assertEqual(text.splitlines()[1], '\t'.join(community.COLUMNS))

    def test_files(self):
        with tempfile.TemporaryDirectory() as t:
            src, out = pathlib.Path(t, 'i.json'), pathlib.Path(t, 'c.tsv')
            src.write_text(json.dumps([[issue(1, category='works', game='Game A (0100AAAA00010000)')], []]), encoding='utf-8')
            rows = community.write(community.load([src]), out, '2026-01-01')
            self.assertEqual(len(rows), 1)
            self.assertIn('Snapshot 2026-01-01', out.read_text(encoding='utf-8'))


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class OnTheJvm(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = pathlib.Path(tempfile.mkdtemp(prefix='compatlist_'))
        javarun.run(['javac', '-d', str(cls.tmp), str(J / 'CompatList.java'), str(J.parents[1] / 'peanuts/ui/ArabicText.java'), str(TEST)], check=True)
        r = javarun.run(['java', '-cp', str(cls.tmp), 'dev.nxnative.android.CompatListJvmTest'], capture_output=True, encoding='utf-8')
        assert r.returncode == 0, r.stderr
        cls.out = dict(l.split('\t', 1) for l in r.stdout.splitlines())

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_merge(self):   # games.tsv first, a profile it lacks after, then games players say work with no profile; a report with no works is left out
        self.assertEqual(self.out['merge'], '0100AAAA00010000|Switch 1|tested|true;0400BBBB00020000|Switch 2|experimental|false;'
                                            '0100CCCC00030000|Switch 1|experimental|false;|GameCube||true;')

    def test_added(self):   # the version that added a game, nothing when the list lacks it; a version typed in the search finds its games
        self.assertEqual(self.out['added'], 'added in 1.4.0 or earlier|añadido en la 2.0.4||B,B,A,,ABC,B,A,,')

    def test_lines(self):
        self.assertEqual(self.out['line_en'], 'Works for 5 players · 1 report of a problem · tested in 1.6.3 · Adreno 740, Adreno 750 · ~52 fps')
        self.assertEqual(self.out['line_es'], 'Funciona según 5 jugadores · 1 reporte de un problema · probado en 1.6.3 · Adreno 740, Adreno 750 · ~52 fps')
        self.assertEqual(self.out['line_none'], 'null')
        self.assertEqual(self.out['versions'], '1.0.0, 1.2.0|juego base|')
        self.assertEqual(self.out['status'], 'Funciona (probado por nosotros)|Has a profile, not tested by us yet')
        self.assertEqual(self.out['valid'], 'true false false false')
        self.assertEqual(self.out['fold'], 'pokemon evolution')

    def test_gpus(self):   # short names, each once, 4 and "+N"
        self.assertEqual(self.out['gpus'], 'Xclipse 960, Adreno 750, Mali-G720 MC8, Adreno 740 +1|')

    def test_singular(self):
        self.assertEqual(self.out['one'], '1 dice que corre en otro emulador')

    def test_our_label(self):   # 3 players on a current app: never "not tested"; an older series does not count
        self.assertEqual(self.out['ours'], 'Aún no probado en Android')
        self.assertEqual(self.out['ours3'], 'Tiene perfil; los jugadores confirman que funciona|Aún no probado en Android')

    def test_unconfirmed_change(self):   # "being tested in 1.6.1" stayed for ever: gone once players on that version say it works
        self.assertEqual(self.out['unconfirmed'], 'true true null true true true false')


class Source(unittest.TestCase):
    def test_wiring(self):
        finder = (J / 'GameFinder.java').read_text(encoding='utf-8')
        self.assertIn('CompatList.merge', finder)
        self.assertIn('HistoryCard.badge', finder)   # New in / Improved in, from the history
        self.assertIn('Theme_DeviceDefault_NoActionBar', finder)   # a full page, not a narrow dialog on a wide screen
        # the list's column is measured EXACTLY (Filled), so its weight-1 list gets the height between the search and the bar (an AT_MOST column gave it 0)
        self.assertIn('LinearLayout page = new Filled(a);', finder)
        self.assertIn('MeasureSpec.AT_MOST) hs = MeasureSpec.makeMeasureSpec(MeasureSpec.getSize(hs), MeasureSpec.EXACTLY)', finder)
        self.assertIn('page.addView(sv, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 1));', finder)
        self.assertLess(finder.index('page.addView(sv,'), finder.index('page.addView(bar);'))   # the bar below the list
        self.assertIn('PREF_REFRESH', finder)
        self.assertIn('CompatList.validCommunity', finder)
        self.assertNotIn('Build.MODEL', finder)   # the refresh sends nothing about the phone
        self.assertIn('GameFinder.open(this)', (J / 'MainActivity.java').read_text(encoding='utf-8'))
        self.assertIn('GameFinder.open(a)', (J / 'GameRequestUi.java').read_text(encoding='utf-8'))

    def test_release_runs_it(self):
        ps = (REPO / 'tools/release/release.ps1').read_text(encoding='utf-8')
        self.assertIn('tools/compat/games_list.py', ps)
        self.assertIn('tools/compat/community.py fetch', ps)
        self.assertIn('dm/tools/tests/test_android_compat_list.py', ps)


if __name__ == '__main__':
    unittest.main()
