"""Persona 5 Strikers' heap fits beside Android's rewritten modules (report #189: SetHeapSize failed, then a write at null heap + 0x9fff30).
The game asks for pool − used memory (rounded down to 2 MB, 1 MB below it in the log); hle_svc.c SetHeapSize refuses a request whose sum with the modules passes the pool."""
from pathlib import Path
import sys
import unittest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'dm/games'))
import profile_guess as pg

PROFILE = REPO / 'dm/games/0100801011C3E000/game.tsv'
LOG_189 = '[dm] [mem] SetHeapSize 0xc9400000 + modules 0x4200000 > app pool 0xcd500000 (used memory reported 0x4000000 + bss 0)\n'
MODULES = 0x4200000   # the log's image_bytes() − bss, module arena +0x4198000 rounded to 2 MB


def keys():
    out = {}
    for line in PROFILE.read_text(encoding='utf-8').splitlines():
        if line and not line.startswith('#') and '\t' in line:
            k, v = line.split('\t', 1)
            out.setdefault(k.strip(), v.split('\t')[0].strip())
    return out


class P5sHeap(unittest.TestCase):
    def test_heap_signals_of_the_report(self):   # the heap check's rule read on the player's log asks for what the profile now has
        g = keys()
        self.assertEqual(pg.heap_signals(LOG_189, {**g, 'mem_used': '0x4000000'})['mem_used'][0], g['mem_used'])

    def test_request_fits_beside_the_modules(self):
        g = keys()
        pool, used = int(g['app_pool'], 0), int(g['mem_used'], 0)
        old_request = 0xc9400000
        self.assertGreater(old_request + MODULES, pool)   # the report's failure, reproduced by the same sum
        request = old_request - (used - 0x4000000)   # the game's request moves down by the extra used memory it is told about
        self.assertLessEqual(request + MODULES, pool)
        self.assertGreaterEqual(used, MODULES)   # used memory covers the image, as on hardware

    def test_profile_reports_used_memory_once(self):
        rows = [l for l in PROFILE.read_text(encoding='utf-8').splitlines() if l.startswith('mem_used\t')]
        self.assertEqual(len(rows), 1)


if __name__ == '__main__':
    unittest.main()
