"""Xenoblade Chronicles 3's loading screens without a frame limit: its profile's code plan run on ARM64, without game files.

What it holds to: the loads go faster, and the loading wheel, the "Loading..." dots and the game's timers keep their normal speed, in play too.
Optional dependency: unicorn. On macOS its JIT needs execution outside the sandbox.
"""
from pathlib import Path
import struct
import unittest

try:
    import unicorn as uc
    from unicorn import arm64_const as arm
except ImportError:
    uc = arm = None

BUILD = '82d187fe9ef9be921b8e1b1cddf7bd28'
GAME = Path(__file__).resolve().parents[2] / 'games/010074F013262000/game.tsv'
BASE, CODE, DATA, OBJ, SITES = 0x10000000, 0x14000000, 0x14004000, 0x16000000, (0xf000, 0x1015000, 0x101d000, 0x124f000)
PLAY, LOAD = 1.0, 0.0   # aux+0x4, what the load_f32 row writes


def bits(f): return struct.unpack('<I', struct.pack('<f', f))[0]
def single(w): return struct.unpack('<f', struct.pack('<I', w & 0xffffffff))[0]


@unittest.skipIf(uc is None, 'optional ARM64 execution dependency: unicorn')
class Loads(unittest.TestCase):
    def setUp(self):
        self.u = u = uc.Uc(uc.UC_ARCH_ARM64, uc.UC_MODE_ARM)
        for a, n in ((CODE, 0x8000), (OBJ, 0x1000), *((BASE + s, 0x1000) for s in SITES)): u.mem_map(a, n)
        for line in GAME.read_text(encoding='utf-8').splitlines():
            f = line.split('\t')
            if f[:2] == ['fpslocker_plan', BUILD] and (f[2][0] != 'm' or int(f[2][1:], 16) & ~0xfff in SITES): self.put(f[2], f[4])

    def put(self, where, word):   # one row, with the relocations of dm/host/fpslocker_plan.h
        at = {'m': BASE, 'c': CODE, 'd': DATA}[where[0]] + int(where[1:], 16)
        if word[0] == 'p':
            reg, off = word[1:].split(':')
            pages = ((DATA + int(off, 16)) >> 12) - (at >> 12)
            w = 0x90000000 | (pages & 3) << 29 | (pages >> 2 & 0x7ffff) << 5 | int(reg)
        elif word[0] in 'bt' and word[1:3] == '0x':
            w = 0x14000000 | (({'b': CODE, 't': BASE}[word[0]] + int(word[1:], 16) - at) >> 2 & 0x3ffffff)
        else:
            w = int.from_bytes(bytes.fromhex(word), 'little')
        self.u.mem_write(at, struct.pack('<I', w))

    def site(self, at, zero=True, **regs):   # from the changed word to the one after it, with the flags the game's compare left
        for r, v in regs.items(): self.u.reg_write(getattr(arm, 'UC_ARM64_REG_' + r.upper()), bits(v) if r[0] == 's' else v)
        self.u.reg_write(arm.UC_ARM64_REG_NZCV, 0x40000000 if zero else 0x20000000)
        self.u.emu_start(BASE + at, BASE + at + 4, count=40)
        self.assertEqual(self.u.reg_read(arm.UC_ARM64_REG_PC), BASE + at + 4)

    def s(self, n): return single(self.u.reg_read(getattr(arm, f'UC_ARM64_REG_S{n}')))

    def frame(self, seconds, fps, state):   # the root update's end, main+0xf440: the frame's time x 30 in s0, 30 in s2, the rate at +0x210
        self.u.mem_write(DATA + 4, struct.pack('<f', state))
        self.u.mem_write(OBJ + 0x210, struct.pack('<I', fps))
        self.site(0xf440, zero=False, x19=OBJ, s0=seconds * 30, s1=seconds * fps, s2=30.0)
        self.assertEqual(self.u.reg_read(arm.UC_ARM64_REG_NZCV), 0x20000000)   # the game's b.hi comes next
        self.assertAlmostEqual(struct.unpack('<f', self.u.mem_read(OBJ + 0x21c, 4))[0], seconds * 30, places=5)

    def clips(self, running=True):   # what the two UI clocks add to a clip of rate 1 in this frame, in frames of its 30 a second
        self.site(0x101d7e4, zero=running, s0=30.0 * (1 / 30), s1=0.0)
        pane = self.s(8)
        self.site(0x10155d4, zero=running, s0=1 / 30, s1=0.0)
        return pane, self.s(0) * 30

    def second(self, frames, fps, state):
        total = [0.0, 0.0]
        for seconds in frames:
            self.frame(seconds, fps, state)
            for i, step in enumerate(self.clips()): total[i] += step
        return total

    def test_the_wheel_turns_at_its_normal_speed(self):
        # A second of play at both caps, and of the loading screens as they ran on a phone: about 100 frames a second in a fast travel, 300 after Continue
        for what, frames, fps, state in (('play at 30', [1 / 30] * 30, 30, PLAY), ('play at 60', [1 / 60] * 60, 60, PLAY),
                                         ('fast travel', [1 / 100] * 100, 60, LOAD), ('Continue', [1 / 300] * 300, 60, LOAD),
                                         ('uneven load', [0.002, 0.018] * 50, 60, LOAD)):
            with self.subTest(what):
                for got in self.second(frames, fps, state): self.assertAlmostEqual(got, 30, delta=0.01)

    def test_a_late_frame_in_play_does_not_move_the_ui_more(self):
        self.frame(1 / 20, 30, PLAY)
        for got in self.clips(): self.assertAlmostEqual(got, 1, places=6)

    def test_a_paused_clip_stays_still(self):
        self.frame(1 / 100, 60, LOAD)
        self.assertEqual(self.clips(running=False), (0, 0))

    def test_the_games_own_limiter_waits_in_play_only(self):   # main+0x124fb04: the frame's length in s0, 0.997 in w22
        for state, wait in ((PLAY, 1 / 30), (LOAD, 0)):
            self.u.mem_write(DATA + 4, struct.pack('<f', state))
            self.site(0x124fb04, s0=1 / 30, w22=bits(0.997))
            self.assertAlmostEqual(self.s(0), wait, places=6)
            self.assertAlmostEqual(self.s(1), 0.997, places=6)

    def test_timers_take_a_short_loading_frame_as_it_is(self):   # main+0xf414: the measured frame in s0, 1 / fps in s1; "less" (N) makes the game use 1 / fps
        for state, floored in ((PLAY, True), (LOAD, False)):
            self.u.mem_write(DATA + 4, struct.pack('<f', state))
            self.site(0xf414, s0=1 / 300, s1=1 / 60)
            self.assertEqual(bool(self.u.reg_read(arm.UC_ARM64_REG_NZCV) >> 31), floored)


if __name__ == '__main__': unittest.main()
