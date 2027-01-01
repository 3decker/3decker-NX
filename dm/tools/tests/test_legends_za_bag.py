"""Pokémon Legends: Z-A's guard (dm/games/0100F43008C44000/patches.py): the function that makes the bag's lists leaves out an item with a count and no pocket, and writes nothing to it.
Placed by the real rewriter in a made-up function with the same loop (no game files); the replay needs unicorn and is skipped without it."""
import importlib
import struct
import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(TOOLS), str(TOOLS / 'tests')]
import test_match_stubs as stubs   # noqa: E402
from nso_match import Image, read_patch_table   # noqa: E402

try: uc = importlib.import_module('unicorn')
except ImportError: uc = None

GAME = TOOLS.parent / 'games/0100F43008C44000/patches.py'
BUILDS = [r.split('\t') for r in (GAME.parent / 'game.tsv').read_text(encoding='utf-8').splitlines() if r.startswith('build\t')]
BUILD = 'b1f12fd919eae86ab8a978317677e64b'
GATE, = read_patch_table(GAME.with_name('patches.tsv'))['OBS'][BUILD]   # (offset, number, the site's word, why)
F, SIZE, NOP, RET = 0x1000, 0x2F8, stubs.NOP, stubs.RET
SITE, NEXT, END = F + 0x138, F + 0x158, F + 0x2B4


def text(shift=0xd3607f68):
    w = [NOP] * (SIZE // 4)
    def put(at, *new): w[at // 4:at // 4 + len(new)] = new
    def b(frm, to, word=0x14000000): return word | ((to - frm) >> 2 & 0x3ffffff)
    def bc(frm, to, word): return word | ((to - frm) >> 2 & 0x7ffff) << 5
    put(0, 0xa9bd4ff4)                                       # stp x20, x19, [sp, #-0x30]!; x22 = items, x23 = 0, x19 = the lists, x0 = the bag
    put(4, 0xaa0003f4, 0xaa0103f3, 0x2a0203f6, 0x2a1f03f7)   # mov x20, x0; mov x19, x1; mov w22, w2; mov w23, wzr
    put(0x14, b(0x14, 0x12C))
    put(0x12C, 0xf8777a9b, 0xd360ff68, bc(0x134, 0x158, 0xb4000008))   # ldr x27, [x20, x23, lsl #3]; lsr x8, x27, #0x20; cbz x8, next
    put(0x138, shift, 0x8b886e68, 0x91004118)                # lsl x8, x27, #0x20; add x8, x19, x8, asr #27; add x24, x8, #0x10
    put(0x144, 0xf9400709, 0xb8004537, 0xf9000709)           # ldr x9, [x24, #8]; str w23, [x9], #4; str x9, [x24, #8]
    put(0x158, 0xf94003f8, 0x110006f7, 0x6b1602ff, bc(0x164, 0x12C, 0x54000003))   # ldr x24, [sp]; add w23, w23, #1; cmp w23, w22; b.lo
    put(0x168, b(0x168, 0x2B4))
    put(0x2B4, 0xa9464ff4, RET)                              # ldp x20, x19, [sp, #0x60]: the gate's word
    return stubs.text_with_functions(0x10000, {F: w})


def source(t, build=None, gate=False):
    im = Image(bytes(t), len(t), traps=True)
    return GAME.read_text(encoding='utf-8') + f'\n_LISTS = ({SIZE}, [{im.fingerprint(F)!r}])\n' + (f'OBS = {{{build!r}: [{(END, *GATE[1:])!r}]}}\n' if gate else '')


class LegendsZaBag(stubs.StubRewrite):
    for _n in [n for n in dir(stubs.StubRewrite) if n.startswith('test_')]: locals()[_n] = None   # only its rewrite()

    def test_the_build_is_the_one_read(self):
        self.assertEqual([r[2:4] for r in BUILDS], [['2.0.2', f'main={BUILD}']])

    def test_another_main_is_left_alone(self):
        t = text(shift=0xd3607f69)   # lsl x9, ...
        for name, bad, src in (('other words', t, source(t)), ("the game's fingerprint", text(), GAME.read_text(encoding='utf-8'))):
            with self.subTest(name):
                _, img, cuts, log = self.rewrite('0100deadbeef7001', bytes.fromhex('55' * 16), bad, src)
                self.assertIn('[RED] stub', log); self.assertNotIn('bag', cuts); self.assertEqual(img[F:F + SIZE], bytes(bad[F:F + SIZE]))

    def test_placed_and_replayed(self):
        t = text(); bid = '66' * 16
        fx, img, cuts, log = self.rewrite('0100deadbeef7000', bytes.fromhex(bid), t, source(t, bid, gate=True))
        self.assertIn(f'matched the function at {F:#x}', log); self.assertNotIn('[RED] stub', log); self.assertEqual(cuts.count('[function match]'), 1)
        self.assertGreaterEqual(stubs.branch_target(img, SITE), int(fx['PATCH_OFF'], 16)); self.assertGreaterEqual(stubs.branch_target(img, END), int(fx['PATCH_OFF'], 16))
        same = bytearray(img[F:F + SIZE]); same[SITE - F:SITE - F + 4] = t[SITE:SITE + 4]; same[END - F:END - F + 4] = t[END:END + 4]
        self.assertEqual(bytes(same), bytes(t[F:F + SIZE]))   # the guard's branch and the gate's, nothing else
        if uc is None: self.skipTest('no unicorn: placed, not replayed')
        from unicorn.arm64_const import UC_ARM64_REG_SP, UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2, UC_ARM64_REG_X22
        BAG, LISTS, ROOM, STACK = 0x500000, 0x510000, 0x520000, 0x530000

        def run(image, items):   # items: (pocket, count); the lists, the count left out, whether the bag is as it was
            e = uc.Uc(uc.UC_ARCH_ARM64, uc.UC_MODE_ARM); e.mem_map(0, 0x1000000); e.mem_write(0, bytes(image))
            bag = b''.join(struct.pack('<iI', *i) for i in items); e.mem_write(BAG, bag)
            for p in range(9): e.mem_write(LISTS + 0x10 + p * 32, struct.pack('<2Q', ROOM + p * 0x100, ROOM + p * 0x100))
            for r, v in ((UC_ARM64_REG_X0, BAG), (UC_ARM64_REG_X1, LISTS), (UC_ARM64_REG_X2, len(items)), (UC_ARM64_REG_SP, STACK)): e.reg_write(r, v)
            e.emu_start(F, END, count=2000)
            out = []
            for p in range(9):
                a, b = struct.unpack('<2Q', e.mem_read(LISTS + 0x10 + p * 32, 16)); out.append(list(struct.unpack(f'<{(b - a) // 4}I', e.mem_read(a, b - a))))
            return out, e.reg_read(UC_ARM64_REG_X22), bytes(e.mem_read(BAG, len(bag))) == bag
        good = [(-1, 0), (0, 5), (3, 1), (8, 999), (0, 2)]
        self.assertEqual(run(t, good), run(img, good))   # a sound bag: the game's own words and the placed ones do the same
        self.assertEqual(run(img, good)[:2], ([[1, 4], [], [], [2], [], [], [], [], [3]], 5))
        lists, x22, kept = run(img, [(0, 5), (-1, 999), (2, 7), (-1, 999), (-1, 0)])
        self.assertEqual((lists[0], lists[2], sum(map(len, lists)), x22, kept), ([0], [2], 2, 2 << 32 | 5, True))

    def test_the_gate_s_number(self):
        root = TOOLS.parents[1]
        self.assertIn('OBS_ZA_BAG = 45,', (root / 'dm/host/dm.h').read_text(encoding='utf-8')); self.assertIn('\nOBS_ZA_BAG\t45\n', (root / 'peanuts/obs-gates.tsv').read_text(encoding='utf-8'))
        host = (root / 'dm/host/android/za_bag.c').read_text(encoding='utf-8')
        self.assertIn('r[22] >> 32', host); self.assertNotIn('] =', host)   # it writes no register


del stubs.StubRewrite


if __name__ == '__main__':
    unittest.main()
