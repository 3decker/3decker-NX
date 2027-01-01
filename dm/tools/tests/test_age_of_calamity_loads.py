"""Hyrule Warriors: Age of Calamity's stubs (dm/games/01002B00111A2000/patches.py): reading ahead leaves room for the texture uploads, and an upload buffer that finds none is asked for
again. Placed by the real rewriter in made-up code (no game files) and replayed with unicorn (skipped without it). The fix is nxnative's (678b7ebe, MIT)."""
import importlib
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

try: uc = importlib.import_module('unicorn')
except ImportError: uc = None

GAME = TOOLS.parent / 'games/01002B00111A2000/patches.py'
AHEAD, UPLOAD, PLT, GOT, MB = 0x1000, 0x1400, 0x1800, 0x26008, 1 << 20
NOP, RET = stubs.NOP, stubs.RET
SLEEP = b'_ZN2nn2os11SleepThreadENS_8TimeSpanE'


def text(limit_off=0x14c, upload_size=0x91072021, sleep=SLEEP):
    a = [NOP] * 63 + [RET]
    def put(words, at, *new): words[at:at + len(new)] = new
    put(a, 4, 0x531a7c00 | 1 << 5 | 9, 0x35000000 | 40 << 5 | 9)                                       # lsr w9, w1, #26; cbnz w9
    put(a, 7, 0x91000000 | 0x148 << 10 | 19 << 5 | 21, 0x91000000 | limit_off << 10 | 19 << 5 | 22)    # add x21, x19, #count; add x22, x19, #limit
    put(a, 9, 0x885ffc00 | 21 << 5 | 8, 0x11000508, 0x8809fc00 | 21 << 5 | 8, 0x885ffc00 | 22 << 5 | 10)
    put(a, 14, 0x6b0a011f, 0x5400000c | 20 << 5)                                                       # cmp w8, w10; b.gt
    put(a, 18, 0xf9400008, 0xf9401908, 0xd63f0100, 0xb4000000 | 19 << 5)                               # heap->Allocate; cbz x0 -> 40
    put(a, 40, 0x885ffc00 | 21 << 5 | 8, 0x51000508, 0x8809fc00 | 21 << 5 | 8)
    u = [NOP] * 79 + [RET]
    put(u, 4, 0x528000a8, 0x910003e2, upload_size, 0xf9400008, 0xf9401908, 0xd63f0100, NOP, 0xb4000000 | 30 << 5)   # mov w8, #5; mov x2, sp; add x1, x1, #0x1c8 ...; a word before cbz
    put(u, 14, 0x91071c00, 0x52800441)
    t = stubs.text_with_functions(0x20000, {AHEAD: a, UPLOAD: u})
    struct.pack_into('<4I', t, PLT, nso_asm.ADRP(16, PLT, GOT), nso_asm.LDRX(17, 16, (GOT & 0xfff) // 8), nso_asm.ADDI(16, 16, GOT & 0xfff), 0xd61f0220)
    # .dynamic with one jump slot, in the text for the test: MOD0's first offset names it
    dyn, rela, sym, names = 0x1c000, 0x1c100, 0x1c200, 0x1c300
    struct.pack_into('<i', t, 0x14, dyn - 0x10)
    for i, (tag, value) in enumerate(((20, 7), (23, rela), (2, 24), (5, names), (6, sym), (0, 0))): struct.pack_into('<qQ', t, dyn + i * 16, tag, value)
    struct.pack_into('<QQq', t, rela, GOT, 1 << 32 | 1026, 0); struct.pack_into('<I', t, sym + 24, 1); t[names + 1:names + 2 + len(sleep)] = sleep + b'\0'
    return t


class AgeOfCalamity(stubs.StubRewrite):
    for _n in [n for n in dir(stubs.StubRewrite) if n.startswith('test_')]: locals()[_n] = None   # only its rewrite()

    def search(self, t):
        spec = importlib.util.spec_from_file_location('aoc', GAME); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        rule, = m.MATCH_STUBS['main']; validate_stub(rule)
        return rule['locate'](Image(bytes(t), len(t), traps=True))

    def test_search(self):
        self.assertEqual(self.search(text()), (AHEAD, {'ahead': (20 * 4, 8), 'upload': (9 * 4, 8), 'sleep': PLT}, {'upload buffer': UPLOAD}))
        for name, bad in (('the limit is elsewhere', text(limit_off=0x160)), ('another size', text(upload_size=0x91072421)), ('no SleepThread', text(sleep=b'_ZN2nn2os11YieldThreadEv'))):
            with self.subTest(name), self.assertRaises(MatchError): self.search(bad)

    def test_placed_and_replayed(self):
        t = text(); fx, img, cuts, log = self.rewrite('0100deadbeef7000', bytes.fromhex('77' * 16), t, GAME.read_text(encoding='utf-8'))
        self.assertIn(f'matched the function at {AHEAD:#x}', log); self.assertNotIn('[RED] stub', log)
        self.assertEqual((cuts.count('KIDS read-ahead'), cuts.count('KTGL texture upload buffer')), (1, 1))
        if uc is None: self.skipTest('no unicorn: placed, not replayed')
        import unicorn.arm64_const as r
        HEAP, TABLE, HOST, STACK, PARAM, GIVEN = 0x500000, 0x501000, 0x510000, 0x520000, 0x521000, 0x1234560
        TOTAL, LARGEST, ALLOC = HOST, HOST + 0x100, HOST + 0x200

        def run(call, size, total=48 * MB, largest=48 * MB, frees_after=None):
            e = uc.Uc(uc.UC_ARCH_ARM64, uc.UC_MODE_ARM); e.mem_map(0, 0x1000000); e.mem_write(0, img); e.mem_write(HEAP, struct.pack('<Q', TABLE))
            for off, fn in ((0x10, LARGEST), (0x28, TOTAL), (0x30, ALLOC)): e.mem_write(TABLE + off, struct.pack('<Q', fn))
            for fn in (TOTAL, LARGEST, ALLOC, PLT): e.mem_write(fn, struct.pack('<I', RET))
            seen = {'alloc': [], 'sleeps': 0, 'largest': largest}
            x = lambda i: e.reg_read(getattr(r, f'UC_ARM64_REG_X{i}'))

            def host(u, at, _s, _d):
                if at not in (TOTAL, LARGEST, ALLOC, PLT): return
                if at == PLT:
                    assert x(0) == 1000000; seen['sleeps'] += 1
                    if seen['sleeps'] == frees_after: seen['largest'] = 48 * MB
                elif at == ALLOC: seen['alloc'].append((x(0), x(1), x(2)))
                got = {TOTAL: total, LARGEST: seen['largest'], ALLOC: GIVEN if x(1) <= seen['largest'] else 0, PLT: 0}[at]
                for i in range(1, 18): u.reg_write(getattr(r, f'UC_ARM64_REG_X{i}'), 0xdead)   # what a call may leave behind
                u.reg_write(r.UC_ARM64_REG_X0, got)
            e.hook_add(uc.UC_HOOK_CODE, host)
            for i, v in ((0, HEAP), (1, size), (2, PARAM), (8, ALLOC), (19, 0x77), (29, 0x99)): e.reg_write(getattr(r, f'UC_ARM64_REG_X{i}'), v)
            e.reg_write(r.UC_ARM64_REG_SP, STACK); e.emu_start(call, call + 4, count=100000)
            self.assertEqual((e.reg_read(r.UC_ARM64_REG_SP), x(19), x(29), e.reg_read(r.UC_ARM64_REG_PC)), (STACK, 0x77, 0x99, call + 4))
            for a in seen['alloc']: self.assertEqual(a, (HEAP, size, PARAM))
            return x(0), len(seen['alloc']), seen['sleeps']
        ahead, upload = AHEAD + 20 * 4, UPLOAD + 9 * 4
        self.assertEqual(run(ahead, 2 * MB, largest=18 * MB), (GIVEN, 1, 0))            # 16 MiB are left
        self.assertEqual(run(ahead, 2 * MB, largest=18 * MB - 1), (0, 0, 0))            # a byte less: read directly
        self.assertEqual(run(ahead, 2 * MB, total=24 * MB, largest=10 * MB), (GIVEN, 1, 0))      # a small heap: a third
        self.assertEqual(run(ahead, 2 * MB, total=24 * MB, largest=10 * MB - 1), (0, 0, 0))
        self.assertEqual(run(ahead, 2 * MB, total=0, largest=3 * MB), (GIVEN, 1, 0))    # a heap that does not say
        self.assertEqual(run(ahead, (1 << 64) - 5), (0, 0, 0))
        self.assertEqual(run(upload, MB), (GIVEN, 1, 0))
        self.assertEqual(run(upload, MB, largest=0, frees_after=3), (GIVEN, 4, 3))      # room after 3 ms
        self.assertEqual(run(upload, MB, largest=0), (0, 1001, 1000))                   # never: the game is told so


del stubs.StubRewrite


if __name__ == '__main__':
    unittest.main()
