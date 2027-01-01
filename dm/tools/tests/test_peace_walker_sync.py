"""METAL GEAR SOLID: Peace Walker's render-thread rule (dm/games/0100C6F01C4F8001 and 010099801C4FA001, patches.py, after nxnative) on made-up code with its shape (no game files):
the locator finds the three functions and the stub writes the order the rule promises; any other code is left alone."""
import importlib.util
import struct
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'dm/tools'))
import nso_match   # noqa: E402
from nso_asm import ADRP, B, BL, LDRX   # noqa: E402

GAMES = ('0100C6F01C4F8001', '010099801C4FA001')
NOP, RET = 0xd503201f, 0xd65f03c0
SIGNAL, WAIT, CLEAR = (f'_ZN2nn2os{n}EPNS0_9EventTypeE' for n in ('11SignalEvent', '9WaitEvent', '10ClearEvent'))


def rule(game):
    spec = importlib.util.spec_from_file_location('pw_' + game, REPO / 'dm/games' / game / 'patches.py')
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    r, = m.MATCH_STUBS['main']; nso_match.validate_stub(r)
    return r


class Module(nso_match.Image):
    def __init__(self, words, functions, imports):
        self.image, self.text_end = struct.pack('<%dI' % len(words), *words), 4 * len(words)
        self.functions, self.imports = functions, imports


def module(done=0x480, flag=0x454, base=0x180, tail=(), break_at=None):
    """The handshake at made-up addresses: 0x100.. wrappers, 0x200 wait_render, 0x300 the thread, 0x400 kick_render, 0x800 the three imports"""
    w = [NOP] * 0x400; f = {}
    def put(at, code): w[at // 4:at // 4 + len(code)] = code
    def fn(at, code): put(at, code); f[at] = at + 4 * len(code)
    for i in range(3): put(0x800 + 16 * i, [ADRP(16, 0x800 + 16 * i, 0x1000), LDRX(17, 16, i), 0x91000210 | (8 * i) << 10, 0xd61f0220])
    put(0x0, [B(0x0, 0x800), B(0x4, 0x810), B(0x8, 0x820)])                                       # jumps to SignalEvent, WaitEvent, ClearEvent
    fn(0x100, [0xf9400000, B(0x104, 0x0)])                                                         # signal
    fn(0x110, [NOP, 0xf9400000, BL(0x118, 0x4), 0x52800020, RET])                                  # wait
    fn(0x130, [0xf9400000, B(0x134, 0x8)])                                                         # clear
    head = [NOP, NOP, 0x52800909, 0x9ba90114] + [NOP] * 12
    at = 0x200 + 4 * len(head)
    fn(0x200, head + [0x91000273 | done << 10, 0x2a1f03e1, 0xaa1303e0, BL(at + 12, 0x110), 0xaa1303e0, 0xa9414ff4, 0xa8c27bfd, B(at + 28, 0x130)])
    fn(0x300, [0x91000014 | (done - 16) << 10, 0x91000275 | done << 10, BL(0x308, 0x110), BL(0x30c, 0x130), 0x39400268 | flag << 10, 0x7100011f, BL(0x318, 0x100)] + [NOP] * 32)
    kick = [0xa9bc7bfd, 0xa9015ff8, 0xa90257f6, 0xa9034ff4, 0x910003fd, 0xaa0003f3, 0x39000001 | flag << 10, 0x91000000 | (done - 16) << 10, BL(0x420, 0x100),
            0xb9400268, 0xaa1303e0, 0x92400114, 0x91000277 | base << 10] + [NOP] * 70
    at = 0x400 + 4 * len(kick)
    fn(0x400, kick + [0xa9434ff4, 0xa94257f6, 0xa9415ff8, 0xa8c47bfd, B(at + 16, 0x900)])
    if break_at is not None: w[break_at // 4] ^= 1 << 29
    m = Module(w, f, {0x1000: SIGNAL, 0x1008: WAIT, 0x1010: CLEAR}); m.end_off = at - 0x400; m.epilogue = 0x200 + 4 * len(head) + 16
    return m


class Ctx:
    def __init__(self, m, base, found, others):
        self.m, self.base, self.found, self.others, self.words, self.puts = m, base, found, others, [], {}
    def here(self): return 0x100000 + 4 * len(self.words)
    def emit(self, w): self.words.append(w)
    def site(self, at, orig): assert self.m.image[at:at + len(orig) // 2] == bytes.fromhex(orig), hex(at)
    def put(self, at, words, why): self.puts[at] = words


class PeaceWalker(unittest.TestCase):
    def test_the_order_it_writes(self):
        for g in GAMES:
            r, m = rule(g), module()
            at, found, others = r['locate'](m)
            self.assertEqual((at, others), (0x400, {'wait_render': 0x200, 'render_thread': 0x300}))
            self.assertEqual(set(others), set(r['others']))
            self.assertEqual({k: found[k] for k in ('do_render_off', 'done_off', 'x23_kick_off')}, {'do_render_off': 0x454, 'done_off': 0x480, 'x23_kick_off': 0x2f0})
            c = Ctx(m, at, found, others); r['stub'](c)
            n = 0x100000
            self.assertEqual(c.words, [
                0xaa0103f4,                          # keep the flag
                0xf9424260, BL(n + 8, 0x4),          # wait for the thread's last frame
                0xf9424260, BL(n + 16, 0x8),         # it is busy from here
                0x39115274, B(n + 24, 0x424),        # the flag; the early wake-up is skipped
                0xf9417ae0, BL(n + 32, 0x0),         # the frame is complete: wake the thread
                0xa9434ff4, B(n + 40, 0x400 + m.end_off + 4)])
            self.assertEqual(c.puts, {0x418: [B(0x418, n)], 0x400 + m.end_off: [B(0x400 + m.end_off, n + 28)], m.epilogue: [0xa9414ff4, 0xa8c27bfd, RET]})

    def test_the_older_build_s_offsets(self):
        at, found, _ = rule(GAMES[0])['locate'](module(done=0x478, flag=0x44c, base=0x178))
        self.assertEqual((found['do_render_off'], found['done_off'], found['x23_kick_off']), (0x44c, 0x478, 0x2f0))

    def test_other_code_is_left_alone(self):
        r = rule(GAMES[0])
        for at in (0x104, 0x114, 0x134, 0x20c, 0x240, 0x244, 0x248, 0x300, 0x304, 0x310, 0x400, 0x418, 0x41c, 0x424, 0x42c):
            with self.subTest(hex(at)), self.assertRaises(nso_match.MatchError): r['locate'](module(break_at=at))

    def test_both_regions_carry_the_same_rule(self):
        a, b = ((REPO / 'dm/games' / g / 'patches.py').read_bytes() for g in GAMES)
        self.assertEqual(a, b)


if __name__ == '__main__':
    unittest.main()
