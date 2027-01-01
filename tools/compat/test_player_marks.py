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
        self.assertIn(pm.PLAYERS, new)
        self.assertIn('more of them report problems', new)
        self.assertLess(new.index(pm.TITLE), new.index('<!-- PEANUTS -->'))
        self.assertEqual(pm.page(new, r), new)

    def test_repository(self):
        self.assertEqual(pm.check(pm.rows()), [])


if __name__ == '__main__':
    unittest.main()
