"""Cadence of Hyrule's heap fits beside Android's rewritten modules (report #1135: SetHeapSize refused, then std::bad_alloc at the start), as test_p5s_heap.py"""
from pathlib import Path
import sys
import unittest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'dm/games'))
import profile_guess as pg

PROFILE = REPO / 'dm/games/01000B900D8B0000/game.tsv'
LOG = '[dm] [mem] SetHeapSize 0xc9400000 + modules 0x5000000 > app pool 0xcd500000 (used memory reported 0x4000000 + bss 0)\n'
MODULES, REQUEST = 0x5000000, 0xc9400000


def keys():
    rows = [l.split('\t') for l in PROFILE.read_text(encoding='utf-8').splitlines() if '\t' in l and not l.startswith('#')]
    return {r[0]: r[1].strip() for r in rows}


class CadenceHeap(unittest.TestCase):
    def test_the_heap_check_asks_for_the_profiles_value(self):
        g = keys()
        self.assertEqual(int(pg.heap_signals(LOG, {**g, 'mem_used': '0x4000000'})['mem_used'][0], 0), int(g['mem_used'], 0))

    def test_request_fits_beside_the_modules(self):
        g = keys()
        pool, used = int(g['app_pool'], 0), int(g['mem_used'], 0)
        self.assertGreater(REQUEST + MODULES, pool)   # the report's failure
        self.assertLessEqual(REQUEST - (used - 0x4000000) + MODULES, pool)
        self.assertGreaterEqual(used, MODULES)


if __name__ == '__main__':
    unittest.main()
