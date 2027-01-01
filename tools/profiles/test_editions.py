#!/usr/bin/env python3
"""The copies of a profile for another edition of its game (editions.py): python tools/profiles/test_editions.py"""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import editions as e

NOT_SETTINGS = {'title_id', 'program_id', 'name', 'ipa', 'build', 'package', 'shader_versions'}


def settings(tsv): return [l.rstrip('\t') for l in tsv.splitlines() if l.strip() and not l.startswith('#') and l.split('\t')[0] not in NOT_SETTINGS]


class Editions(unittest.TestCase):
    def setUp(self): self.rows = e.rows()

    def test_as_their_bases_and_on_their_lists(self):
        self.assertEqual(e.problems(self.rows), [])

    def test_the_settings_are_the_bases(self):
        for i, r in self.rows.items():
            with self.subTest(i): self.assertEqual(settings(e.text(i)), settings(e.text(r['base'])))

    def test_its_own_title_id_name_and_file(self):   # the save folder, the card and the cover go by title ID
        ipas = [e.ip.value(p.read_text(encoding='utf-8'), 'ipa') for p in e.GAMES.glob('*/game.tsv')]
        for i, r in self.rows.items():
            tsv = e.text(i)
            with self.subTest(i):
                self.assertEqual([e.ip.value(tsv, k) for k in ('title_id', 'program_id', 'name')], [i, i, r['name']])
                self.assertIn(ipas.count(e.ip.value(tsv, 'ipa')), (1, ipas.count(None)))   # a profile without the row has none to share
                self.assertNotEqual(r['name'], e.ip.value(e.text(r['base']), 'name'))
                self.assertNotIn(r['base'], self.rows)   # never a copy of a copy

    def test_every_module_is_compared(self):   # with another sdk or subsdk Prepare stops (DumpLayout.find); only PAC-MAN WORLD 2's profile leaves one unnamed
        self.assertEqual({i: e.unnamed(r, e.text(i)) for i, r in self.rows.items() if e.unnamed(r, e.text(i))}, {'010065A01CFB6000': ['subsdk0']})
        for i, r in self.rows.items():
            for b in e.builds(r):
                with self.subTest(i): self.assertTrue(all(re.fullmatch('[0-9a-f]{32,40}', x) for x in e.named(b).values()) and {'main', 'sdk'} <= set(e.named(b)))

    def test_a_base_under_another_number(self):   # "458752=589824": the number is the base's other build there
        r = self.rows['0100FA30239FA000']
        self.assertEqual([b.split('\t')[1:3] for b in e.builds(r)], [['v393216', '?'], ['v458752', '?']])
        self.assertTrue(e.named(e.builds(r)[1])['main'].startswith('53e2366a'))

    def test_the_known_faults_are_said(self):
        for i, r in self.rows.items():
            if r['faults']: self.assertIn(r['faults'], (e.GAMES / i / 'README.md').read_text(encoding='utf-8'))
        for i in ('01006CF00CF60000', '010084D00CF5E000', '010020100CF62000'): self.assertRegex(self.rows[i]['faults'], 'missing text.*black')


if __name__ == '__main__': unittest.main()
