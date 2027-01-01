"""Mortal Kombat 1's uniform buffer pool, versions 1.0.0 and 1.29.0 (dm/games/01006560184E6000/patches.tsv): its spin lock is given back after a barrier. The rows are run as the rewriter runs them
(nso_match.py frame_step_program), without game files: each of the seven stores goes to a stub that holds dmb ish, the same store and a branch to the word after it."""
from pathlib import Path
import struct
import sys
import types
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'dm/tools'))
import nso_match   # noqa: E402

# build → (the lock's offset in its page, {the store's offset → the register with that page})
BUILDS = {
    '08e8842919224d63e3b0e27c8cbcdb8f': (0x1e8, {0xf313c0: 8, 0xf31884: 8, 0x139b320: 8, 0x19a6848: 8, 0x21b8dc8: 9, 0x49b4458: 8, 0x49b4824: 8}),   # 1.0.0
    '6e3d5f5c37d6ab858d2fd8bab6946bee': (0x1b8, {0x1417604: 8, 0x1417b08: 8, 0x1872d48: 8, 0x1ed9e80: 8, 0x2817d38: 9, 0x507d110: 8, 0x507d520: 8}),   # 1.29.0
}
DMB_ISH = 0xD5033BBF
AREA = 0x6700000   # where the patch area could be


def target(at, w):
    assert w >> 26 == 5, f'{w:#x} is no b'
    d = w & 0x3FFFFFF
    return at + 4 * (d - ((d >> 25) << 26))


class PoolLock(unittest.TestCase):
    def test_each_store_runs_after_a_barrier(self):
        table = nso_match.read_patch_table(ROOT / 'dm/games/01006560184E6000/patches.tsv')['FRAME_STEP']
        self.assertEqual(set(table), set(BUILDS))
        for build, (lock, stores) in BUILDS.items():
            with self.subTest(build=build): self.check(table[build], lock, stores)

    def check(self, step, lock, stores):
        self.assertFalse(step.reads_state)   # no frame clock comes with it
        area, sites, puts = [], {}, {}
        step(types.SimpleNamespace(here=lambda: AREA + 4 * len(area), emit=area.append, site=lambda o, b: sites.__setitem__(o, bytes.fromhex(b)),
                                   put=lambda o, words, why: puts.__setitem__(o, words), state=None))
        store = {o: 0xB9000000 | lock // 4 << 10 | r << 5 | 31 for o, r in stores.items()}   # str wzr, [xr, #lock]
        self.assertEqual(sites, {o: struct.pack('<I', w) for o, w in store.items()})
        self.assertEqual(set(puts), set(stores))
        for o, words in puts.items():
            self.assertEqual(len(words), 1)
            at = target(o, words[0]); i = (at - AREA) // 4
            self.assertEqual(area[i:i + 2], [DMB_ISH, store[o]], hex(o))
            self.assertEqual(target(at + 8, area[i + 2]), o + 4, hex(o))
        self.assertEqual(len(area), 3 * len(stores))   # nothing else


if __name__ == '__main__':
    unittest.main()
