"""3DECKER: compat_table.py on issues as GitHub's API gives them (an issue form's body: "### <label>", a blank line, the answer)."""
import json
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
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


if __name__ == '__main__':
    unittest.main()
