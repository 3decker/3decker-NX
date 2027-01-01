#!/usr/bin/env python3
"""3DECKER-NX: player_marks.py: what counts as a report that a game works, and that the four places agree. python -I tools/compat/test_player_marks.py"""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import player_marks as pm  # noqa: E402

ID = '0100ABCDEF012000'


def report(n, cat, stars='', minutes='', device='A', labels=(), gid=ID):
    box = f'category: {cat}\nrating: {stars}\ngame: A Game ({gid})\napp: 3decker-NX 2.1.{n} standard\ndevice: {device}\ngpu: Adreno (TM) 740\nsession_min: {minutes}\n'
    return {'number': n, 'labels': [{'name': x} for x in labels], 'state_reason': '', 'body': '```text\nformat: 1\n' + box + '```\n'}


class Count(unittest.TestCase):
    def one(self, *reports):
        return pm.count(list(reports), {ID}, '2027-01-01').get(ID)

    def test_what_counts(self):
        self.assertIsNone(self.one(report(1, 'works', 5, '0')))          # no run in the log
        self.assertIsNone(self.one(report(1, 'works', 3, '20')))         # it runs, not that it works
        self.assertIsNone(self.one(report(1, 'crash', '', '20')))
        self.assertIsNone(self.one(report(1, 'works', 5, '20', labels=['spam'])))
        r = self.one(report(1, 'works', 5, '20'), report(2, 'works', 4, '3'), report(3, 'crash', device='B'), report(4, 'performance'))
        self.assertEqual((r['works'], r['models'], r['minutes'], r['other_models'], r['crash'], r['performance']), (2, 1, 20, 1, 1, 1))
        self.assertEqual((r['app_first'], r['app_last'], r['gpus'], r['reports']), ('2.1.1', '2.1.2', 'Adreno 740', '#1 #2'))

    def test_page(self):
        r = {k: str(v) for k, v in self.one(report(1, 'works', 5, '20'), report(3, 'crash', device='B'), report(4, 'crash', device='C')).items()}
        old = '# A Game\n\n> **3decker-NX:** profile (MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs are its author\'s.\n\nText.\n\n<!-- PEANUTS -->\n## Open\n'
        new = pm.page(old, r)
        self.assertFalse(pm.games_list.UNTESTED.search(new))
        self.assertIn('**Most reports say it closes (1 that it works, 2 of problems); ' + pm.OURS, new)
        self.assertLess(new.index(pm.TITLE), new.index('<!-- PEANUTS -->'))
        self.assertEqual(pm.page(new, r), new)
        better = dict(r, crash='0', works='3')
        self.assertIn('**Players report it working in this app; ' + pm.OURS, pm.page(new, better))
        self.assertEqual(pm.page(pm.page(new, better), r), new)

    def test_verdict(self):
        def says(works, **bad):
            return ''.join(pm.verdict({'works': works, 'crash': 0, 'graphics': 0, 'performance': 0, 'build': 0, **bad}))
        self.assertEqual(says(2, crash=1), 'players report it working')
        self.assertEqual(says(1, crash=1), "players' reports are mixed (1 that it works, 1 of problems)")
        self.assertEqual(says(3, crash=2), "players' reports are mixed (3 that it works, 2 of problems)")
        self.assertEqual(says(1, crash=5), 'most reports say it closes (1 that it works, 5 of problems)')
        self.assertEqual(says(2, crash=2, graphics=2), 'most reports are of problems (2 that it works, 4 of problems)')
        row = '| A | `X` | Profile, not tested by us; most reports say it closes (1 that it works, 5 of problems); update 1 (v1) |'
        r = {'works': 9, 'crash': 0, 'graphics': 0, 'performance': 0, 'build': 0}
        self.assertEqual(pm.readme_row(row, r), '| A | `X` | Profile, not tested by us; players report it working; update 1 (v1) |')

    def test_repository(self):
        self.assertEqual(pm.check(pm.rows()), [])


if __name__ == '__main__':
    unittest.main()
