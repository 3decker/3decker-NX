"""LEGO MARVEL Super Heroes' first save (dm/games/01006F600FFC8000/patches.py): the changed test sends every slot index outside 0-3 to the same place the original sent -1 to.
The rule itself (its fingerprints) is nxnative's (https://github.com/seedds/nxnative, MIT; seedds, 2bd902bfa) and needs the game's main: not checked here."""
import importlib.util
from pathlib import Path
import struct
import sys
from types import SimpleNamespace
import unittest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'dm/tools'))
from nso_match import validate_stub   # noqa: E402


def taken(code, w0):
    """Runs `cmp / cmn w0, #imm` then `b.cond`: the branch's distance when it is taken, else None."""
    a, b = struct.unpack('<2I', code)
    sub = {0x7100001F: True, 0x3100001F: False}[a & 0xFFC003FF]   # w0, no shift, result dropped
    imm = a >> 10 & 0xFFF
    w0 &= 0xFFFFFFFF
    r = w0 - imm if sub else w0 + imm
    z, c = r & 0xFFFFFFFF == 0, (w0 >= imm if sub else r > 0xFFFFFFFF)
    assert b >> 24 == 0x54 and not b & 0x10
    go = {0: z, 8: c and not z}[b & 15]   # eq, hi
    return (b >> 5 & 0x7FFFF) * 4 if go else None


class FirstSave(unittest.TestCase):
    def test_only_the_four_slots_load(self):
        spec = importlib.util.spec_from_file_location('patches_lego', REPO / 'dm/games/01006F600FFC8000/patches.py'); m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        rule, = m.MATCH_STUBS['main']
        validate_stub(rule)
        sites, puts = [], []
        rule['stub'](SimpleNamespace(base=0x19980, site=lambda off, old: sites.append((off, old)), put=lambda off, words, why: puts.append((off, words))))
        (at, old), = sites
        (to, new), = puts
        self.assertEqual((at, to, len(new)), (0x19a40, 0x19a40, 2))
        self.assertLessEqual(at + 8, 0x19980 + rule['size'])
        old, new = bytes.fromhex(old), struct.pack('<2I', *new)
        no_save = taken(old, -1)
        self.assertIsNotNone(no_save)
        self.assertIsNone(taken(old, 4))   # the fault: the settings slot was loaded as a gameplay save
        for i in range(4): self.assertIsNone(taken(new, i), i)
        for i in (-1, 4, 5, 0x7FFFFFFF): self.assertEqual(taken(new, i), no_save, i)


if __name__ == '__main__': unittest.main()
