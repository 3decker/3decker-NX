"""World War Z's stub (dm/games/010099F013898000/patches.py): the two barriers of its visibility pass, placed by the real rewriter in made-up code. The search is nxnative's
(test_saber_visibility_barrier_locator, MIT); no game files."""
import importlib.util
import struct
import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(TOOLS), str(TOOLS / 'tests')]
import nso_asm   # noqa: E402
import test_match_stubs as stubs   # noqa: E402
from nso_match import Image, MatchError, validate_stub   # noqa: E402

GAME = TOOLS.parent / 'games/010099F013898000/patches.py'
VIS, DIRECT, INDIRECT, BAR = 0x1000, 0x1400, 0x1500, 0x1600
CLEAR, TEST = VIS + 0x200, VIS + 0x2a0
GOT, RENDERER, NOP, RET = 0x9040, 0xa10, 0xd503201f, 0xd65f03c0


def put(words, at, new): words[at // 4:at // 4 + len(new)] = new


def text(got=GOT, second_got=None, clear=0x321f07e0):
    vis = [NOP] * 0xc8 + [RET]
    put(vis, CLEAR - VIS - 12, [clear, 0x2a1803e1, 0x320003e2, nso_asm.BL(CLEAR, DIRECT)])                 # pass 6: the clear
    put(vis, CLEAR - VIS + 0x40, [0x2a1f03e0, 0x2a1803e1, 0x2a1503e2])                                     # pass 0
    put(vis, TEST - VIS - 8, [0xf9455a81, 0x321f03e0, nso_asm.BL(TEST, INDIRECT), 0x320007e0, 0x2a1803e1, 0x320003e2, NOP, 0xf9400320 | RENDERER // 8 << 10])   # 2 and 3
    bar = lambda at, slot: [0xf954f268, nso_asm.ADRP(9, at + 4, slot), 0x321d03e1, nso_asm.LDRX(9, 9, (slot & 0xfff) // 8), 0x91028100, 0xd63f0120]
    b = [NOP] * 0x14 + bar(BAR + 0x50, got) + [RET]
    fns = {VIS: vis, DIRECT: [NOP, RET], INDIRECT: [NOP, RET], BAR: b}
    if second_got: fns[0x1700] = bar(0x1700, second_got) + [RET]
    return stubs.text_with_functions(0x8000, fns)


class WorldWarZ(stubs.StubRewrite):
    for _n in [n for n in dir(stubs.StubRewrite) if n.startswith('test_')]: locals()[_n] = None   # only its rewrite()

    def search(self, t):
        spec = importlib.util.spec_from_file_location('wwz', GAME); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        rule, = m.MATCH_STUBS['main']; validate_stub(rule)
        return rule['locate'](Image(bytes(t) + bytes(0x4000), len(t)))

    def test_search(self):
        self.assertEqual(self.search(text()), (VIS, {'clear_off': 0x200, 'pass0_off': 0x240, 'test_off': 0x2a0, 'renderer_off': RENDERER, 'barrier_off': 0x50, 'barrier_got': GOT},
                                               {'direct': DIRECT, 'indirect': INDIRECT, 'barrier': BAR}))
        for name, bad in (('two barrier entries', text(second_got=GOT + 8)), ('another pass', text(clear=0x52800020))):
            with self.subTest(name), self.assertRaises(MatchError): self.search(bad)

    def test_both_calls_go_through_the_barrier(self):
        fx, img, cuts, log = self.rewrite('0100deadbeef5000', bytes.fromhex('33' * 16), text(), GAME.read_text(encoding='utf-8'))
        self.assertNotIn('[RED] stub', log); self.assertNotIn('FPS_STATE_OFF', fx)
        word = lambda a: struct.unpack_from('<I', img, a)[0]
        for call, target in ((CLEAR, DIRECT), (TEST, INDIRECT)):
            w = word(call); self.assertEqual(w >> 26, 0b100101)
            at = call + (((w & 0x3ffffff) ^ 0x2000000) - 0x2000000) * 4
            self.assertGreaterEqual(at, int(fx['PATCH_OFF'], 16))
            self.assertEqual([word(at + 4 * i) for i in range(10)],
                             [nso_asm.STP_PRE(31, 30, 31, -16), nso_asm.BL(at + 4, target), nso_asm.LDRX(8, 25, RENDERER // 8), nso_asm.LDRX(8, 8, 0x29e0 // 8), nso_asm.ADDI(0, 8, 0xa0), 0x52800421,
                              nso_asm.ADRP(9, at + 24, GOT), nso_asm.LDRX(9, 9, (GOT & 0xfff) // 8), nso_asm.LDP_POST(31, 30, 31, 16), 0xd61f0120])
        self.assertEqual(cuts.count('Saber: '), 2)

    def test_another_main_is_left_alone(self):
        _, img, cuts, log = self.rewrite('0100deadbeef5001', bytes.fromhex('44' * 16), text(clear=0x52800020), GAME.read_text(encoding='utf-8'))
        self.assertIn('[RED] stub', log); self.assertNotIn('Saber: ', cuts)
        self.assertEqual(struct.unpack_from('<I', img, CLEAR)[0], nso_asm.BL(CLEAR, DIRECT))


del stubs.StubRewrite


if __name__ == '__main__':
    unittest.main()
