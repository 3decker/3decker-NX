"""3DECKER: compat_table.py on issues as GitHub's API gives them (an issue form's body: "### <label>", a blank line, the answer)."""
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import added  # noqa: E402
import compat_table  # noqa: E402


def body(**answers):
    labels = {
        'console': 'Switch 1 or Switch 2 game', 'game': 'Game and version', 'game_other': 'Game and version, if not in the list',
        'rating': 'How it runs', 'fps': 'Frame rate while playing', 'release': '3decker-NX version', 'model': 'Model', 'chip': 'Chip',
        'android': 'Android version', 'driver': "GPU driver (Settings › GPU driver, or the game's own)",
        'driver_version': 'Driver name and version, if not the system driver', 'settings': 'Settings you changed for this game',
        'values': 'The values of those settings', 'app_details': 'Filled by the app',
    }
    return '\n\n'.join(f'### {labels[k]}\n\n{answers.get(k, "_No response_")}' for k in labels)


def issue(n, state_reason=None, labels=('compatibility',), **answers):
    return {'number': n, 'html_url': f'https://github.com/3decker/3decker-NX/issues/{n}', 'created_at': '2026-12-18T01:02:03Z',
            'state_reason': state_reason, 'labels': [{'name': l} for l in labels], 'body': body(**answers)}


class CompatTable(unittest.TestCase):
    def test_table(self):
        issues = [
            issue(10, game='Princess Peach Showtime! 1.0.0 (01007A3009184000)', rating='Great: small glitches that do not get in the way',
                  fps="Steady at the game's own rate (30 or 60)", release='1.3.4 (the newest)', model='samsung SM-F956U',
                  chip='Snapdragon 8 Gen 3 (Adreno 750)', android='Android 16', driver='Turnip Gen8 by StevenMXZ (V-numbers, for example V39)',
                  driver_version='Turnip Gen8 (V39)', values='3decker-NX 1.3.4 (standard)\nDriver: Turnip Gen8 (V39)\nFrame rate cap: 30 fps (changed)'),
            issue(11, game='Princess Peach Showtime! 1.0.0 (01007A3009184000)', rating='Does not start', model='Pixel | 9', chip='Google Tensor'),
            issue(12, game='Another game the app supports, or a Switch 2 game (say which below; not for requests)',
                  game_other='Some Game, 0100AAAABBBB0000, 1.2.0', rating='Playable: it can be finished, with glitches or slowdowns'),
            issue(13, state_reason='not_planned', game='Princess Peach Showtime! 1.0.0 (01007A3009184000)', rating='Perfect: plays'),
            issue(14, labels=('compatibility', 'spam'), game='Princess Peach Showtime! 1.0.0 (01007A3009184000)', rating='Perfect: plays'),
        ]
        rs = compat_table.rows(issues)
        self.assertEqual([r['number'] for r in rs], [10, 11, 12])
        peach = rs[0]
        self.assertEqual((peach['game'], peach['version'], peach['id']), ('Princess Peach Showtime!', '1.0.0', '01007A3009184000'))
        self.assertEqual(peach['rating'], '🟢 Great')
        self.assertEqual(peach['fps'], 'steady')
        self.assertEqual(peach['driver'], 'Turnip Gen8 (V39)')
        self.assertEqual(peach['settings'], 'Frame rate cap: 30 fps (changed)')
        self.assertEqual(peach['app'], '1.3.4')
        self.assertEqual(peach['android'], '16')
        self.assertEqual((rs[2]['game'], rs[2]['id']), ('Some Game', '0100AAAABBBB0000'))
        md = compat_table.markdown(rs)
        self.assertIn('3 reports of 2 games.', md)
        self.assertIn('## Princess Peach Showtime! (01007A3009184000)', md)
        self.assertIn('Pixel \\| 9', md)   # a pipe in an answer does not break the table
        self.assertLess(md.index('[#11]'), md.index('[#10]'))   # newest first

    def test_the_apps_box(self):
        box = ('Game: Princess Peach Showtime! 1.0.0 (01007A3009184000)\nApp: 3decker-NX 1.3.4, 3decker-nx (standard)\nDevice: samsung SM-F956U\n'
               'Chip: Snapdragon 8 Gen 3 (Adreno 750) — GPU Adreno (TM) 750 — SoC SM8650\nRAM: 12 GB\nAndroid: Android 16 (SDK 36)\n'
               'Driver: Turnip Gen8 (V39)\nSettings:\nFrame rate cap: 30 fps (changed)\nUpscaler: FSR')
        r = compat_table.rows([issue(20, app_details=box, rating='Perfect: plays')])[0]
        self.assertEqual((r['game'], r['version'], r['id']), ('Princess Peach Showtime!', '1.0.0', '01007A3009184000'))
        self.assertEqual((r['device'], r['chip'], r['android'], r['driver'], r['app']),
                         ('samsung SM-F956U', 'Snapdragon 8 Gen 3 (Adreno 750)', '16', 'Turnip Gen8 (V39)', '1.3.4'))
        self.assertEqual(r['settings'], 'Frame rate cap: 30 fps (changed); Upscaler: FSR')
        other = compat_table.rows([issue(21, app_details='Game: New Game (0100AAAABBBB0000), a version not in the app\'s list\nSettings:\nall as they came')])[0]
        self.assertEqual((other['game'], other['id'], other['settings']), ('New Game', '0100AAAABBBB0000', 'all as they came'))

    def test_files_and_pages(self):
        with tempfile.TemporaryDirectory() as t:
            src, out = pathlib.Path(t, 'i.json'), pathlib.Path(t, 'C.md')
            src.write_text(json.dumps([[issue(1, game='X 1.0 (0100000000000001)', rating='Perfect: x')], []]), encoding='utf-8')   # --slurp pages
            self.assertEqual(compat_table.main([str(src), str(out)]), 0)
            self.assertIn('1 report of 1 game.', out.read_text(encoding='utf-8'))
            src.write_text('[]', encoding='utf-8')
            compat_table.main([str(src), str(out)])
            self.assertIn('No reports yet.', out.read_text(encoding='utf-8'))


GAMES = [{'id': f'01000000000{i}0000', 'console': c, 'name': n, 'status': s, 'added': v} for i, (n, c, s, v) in enumerate((
    ('Old', 'Switch 1', 'tested', '1.4.0-'), ('Zed', 'Switch 1', 'untested', '2.0.4'), ('Twin', 'Switch 2', 'profile', '2.0.4'),
    ('Twin', 'Switch 1', 'profile', '2.0.4'), ('Ten', 'Switch 1', 'profile', '2.0.10')))]


class Added(unittest.TestCase):
    def test_by_version(self):   # newest first (2.0.10 after 2.0.4 as numbers), the not tested ones marked and first, two of one name told apart
        md = compat_table.markdown([], '', (GAMES, {GAMES[3]['id']}))
        self.assertLess(md.index('<b>2.0.10</b>: 1 game, 1 not tested yet'), md.index('<b>2.0.4</b>: 3 games, 2 not tested yet'))
        self.assertIn('<b>1.4.0 or earlier</b>: 1 game</summary>', md)
        self.assertIn(f'- 🆕 Twin (Switch 2) ({GAMES[2]["id"]})\n- 🆕 Zed\n- Twin ({GAMES[3]["id"]})\n', md)
        self.assertIn('marks the 3 games **not tested yet**', md)

    def test_a_report_of_the_page_counts(self):
        r = {k: '' for k in ('rating', 'fps', 'device', 'chip', 'android', 'driver', 'settings', 'version', 'app')}
        md = compat_table.markdown([{**r, 'game': 'Ten', 'id': GAMES[4]['id'], 'number': 1, 'url': 'u', 'date': 'd'}], '', (GAMES, set()))
        self.assertIn('<b>2.0.10</b>: 1 game</summary>', md)
        self.assertIn('In 3decker-NX since 2.0.10.', md)

    def test_unknown_is_not_said(self):   # no players' file: nothing is called not tested; no versions: no section
        md = compat_table.markdown([], '', (GAMES, None))
        self.assertIn('<b>2.0.4</b>: 3 games</summary>', md)
        self.assertNotIn('not tested', md)
        self.assertNotIn('New games', compat_table.markdown([], '', ([{**g, 'added': '?'} for g in GAMES], set())))
        with tempfile.TemporaryDirectory() as t:
            self.assertEqual(compat_table.listed(pathlib.Path(t)), ([], None))

    def test_first_seen(self):   # in the list without a break: one taken out and brought back is new again; before 1.4.1 all are one
        self.assertEqual(added.first_seen([('1.1.8', {'A', 'B', 'D'}), ('1.4.0', {'A', 'C'}), ('1.4.1', {'A', 'B', 'C'}), ('1.5.0', {'A', 'B', 'C', 'E'})]),
                         {'A': '1.4.0-', 'C': '1.4.0-', 'B': '1.4.1', 'E': '1.5.0'})

    def test_file(self):
        with tempfile.TemporaryDirectory() as t:
            f = pathlib.Path(t, 'a.tsv')
            rows = {'0100000000000001': '2.0.10', '0100000000000002': '2.0.4', '0100000000000003': added.FIRST}
            f.write_text(added.render(rows), encoding='utf-8')
            self.assertEqual(list(added.load(f).items()), [('0100000000000003', added.FIRST), ('0100000000000002', '2.0.4'), ('0100000000000001', '2.0.10')])
            for bad in ('0100000000000001\t2.0\n', '0100000000000001\n', '0100000000000001\t2.0.4\n0100000000000001\t2.0.5\n'):
                f.write_text(bad, encoding='utf-8')
                self.assertRaises(ValueError, added.load, f)

    def test_tags(self):   # a release's list, by the release notes' rules, from its commit
        with tempfile.TemporaryDirectory() as t:
            repo = pathlib.Path(t)

            def put(name, text=''):
                (repo / name).parent.mkdir(parents=True, exist_ok=True)
                (repo / name).write_text(text, encoding='utf-8')

            def commit(tag):
                for a in (('add', '-A'), ('-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-qm', tag), ('tag', tag)):
                    subprocess.run(['git', '-C', t, *a], check=True, capture_output=True)
            subprocess.run(['git', 'init', '-q', t], check=True, capture_output=True)
            a, b, c, d = ('01000000000A0000', '01000000000B0000', '04000000000C0000', '01000000000D0000')
            put('changes/versions.tsv', '# v\n2.0.1\t-\n2.0.0\t2026-01-02\n1.4.0\t2026-01-01\n')
            put('android/app/gradle.properties', f'x=1\nnxGames={a}\n')
            put(f'dm/games/{a}/game.tsv')
            put(f'dm/games/{b}/game.tsv')   # not in nxGames: not offered yet
            commit('v1.4.0')
            put('android/app/gradle.properties', f'x=1\nnxGames={a},{b},{d}\n')   # d has no profile yet
            put('s2/android/app/gradle.properties', f'nxGames={c}\n')
            put('s2/dm/games/04000000000E0000/game.tsv')   # a Switch 2 profile that is not offered
            put(f's2/dm/games/{c}/game.tsv')
            commit('v2.0.0')
            self.assertEqual(added.from_tags(repo, {d: '2.0.1', b: '1.0.0'}), {a: added.FIRST, b: '2.0.0', c: '2.0.0', d: '2.0.1'})
            subprocess.run(['git', '-C', t, 'tag', '-d', 'v1.4.0'], check=True, capture_output=True)
            self.assertRaises(ValueError, added.from_tags, repo, {})

    def test_the_repository(self):   # every shipped game has its version, and the workflow's command line gives the sections
        rows = compat_table.table(added.REPO / compat_table.ASSETS / 'games.tsv')
        have = added.load()
        self.assertEqual([r['name'] for r in rows if have.get(r['id']) != r['added']], [])
        with tempfile.TemporaryDirectory() as t:
            src, out = pathlib.Path(t, 'i.json'), pathlib.Path(t, 'C.md')
            src.write_text('[]', encoding='utf-8')
            self.assertEqual(compat_table.main([str(src), str(out)]), 0)
            self.assertRegex(out.read_text(encoding='utf-8'), r'<b>2\.0\.4</b>: \d+ games')


if __name__ == '__main__':
    unittest.main()
