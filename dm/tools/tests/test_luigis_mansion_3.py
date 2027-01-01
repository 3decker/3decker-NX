"""Luigi's Mansion 3's stub (dm/games/0100DCA0064A6000/patches.py): a skeleton handle of the glows on the screen is checked before it is read, and a missing bone skips its component.
Placed by the real rewriter in made-up code (no game files); the replay of the placed code needs unicorn, and is skipped without it. That fix is nxnative's (MIT).
And its job ring (lm3_job_ring): a batch's limit is stored with a store-release and read with a load-acquire, and either fix is placed without the other."""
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

GAME = TOOLS.parent / 'games/0100DCA0064A6000/patches.py'
BUILDS = [r.split('\t') for r in (GAME.parent / 'game.tsv').read_text(encoding='utf-8').splitlines() if r.startswith('build\t')]
FREE, FRAME, SIZE = 0x1000, 0x4000, 0x144A0
LOOKUP, BNE, NOT_FOUND, NEXT, TABLE = FRAME + 0xDA34, FRAME + 0xDACC, FRAME + 0xDADC, FRAME + 0xE790, 0x2468e0
NOP, RET = stubs.NOP, stubs.RET
SET_LIMIT, LIMIT, TAKE, PUT = 0x1200, 0x1300, 0x1400, 0x1800
STORE, LOAD, COUNT = SET_LIMIT + 0xC, LIMIT + 0x24, 0x246930
DONE = 0x1fffffffffffffff   # what the reader gives for a batch that is over


def text(table=TABLE, free_table=TABLE, minus_one=0x1280001c, store=0xf9000808, take_first=NOP, put_first=0xaa0003e0):
    frame, free = [NOP] * (SIZE // 4 - 1) + [RET], [NOP] * (0xE0 // 4 - 1) + [RET]
    def put(words, at, *new): words[at // 4:at // 4 + len(new)] = new
    at = LOOKUP - FRAME
    put(frame, at, 0xb9400008, 0x92404108, nso_asm.ADRP(9, LOOKUP + 8, table), nso_asm.ADDI(9, 9, table & 0xfff), 0xf8687929, 0xb940152a)   # the handle's slot, and its bones
    put(frame, BNE - FRAME, 0x540000a1); put(frame, NOT_FOUND - FRAME, minus_one)
    put(free, 0x24, nso_asm.ADRP(9, FREE + 0x24, free_table), nso_asm.ADDI(9, 9, free_table & 0xfff))
    set_limit = [0x3100043f, 0x92fc0008, 0x9a880048, store, RET]   # cmn w1, #1; mov x8, #DONE; csel x8, x2, x8, eq; str x8, [x0, #0x10]
    limit = [0xf9400408, 0x91002109, nso_asm.ADRP(10, LIMIT + 8, COUNT), 0x88dffd29, nso_asm.LDRX(10, 10, (COUNT & 0xfff) // 8), 0xb940014a, 0x5100054a, 0x6b0a013f,
             0x54000069, 0xf9400900, RET, 0x92fc0000, RET]   # the batch's count (ldar) against the workers - 1; above: ldr x0, [x8, #0x10], its limit; else DONE
    take, put_batch = [take_first] + [NOP] * (0x398 // 4 - 2) + [RET], [put_first] + [NOP] * (0x148 // 4 - 2) + [RET]
    return stubs.text_with_functions(0x20000, {FREE: free, FRAME: frame, SET_LIMIT: set_limit, LIMIT: limit, TAKE: take, PUT: put_batch})


def source(t):   # the profile's own file with the fingerprints of the made-up functions
    im = Image(bytes(t), len(t), traps=True); names = {'_RENDER_FRAME': FRAME, '_HANDLE_FREE': FREE, '_SET_LIMIT': SET_LIMIT, '_LIMIT': LIMIT, '_TAKE': TAKE, '_PUT': PUT}
    return GAME.read_text(encoding='utf-8') + ''.join(f'\n{n} = ({im.functions[at] - at}, [{im.fingerprint(at)!r}])' for n, at in names.items()) + '\n'


class LuigisMansion3(stubs.StubRewrite):
    for _n in [n for n in dir(stubs.StubRewrite) if n.startswith('test_')]: locals()[_n] = None   # only its rewrite()

    def profile(self):
        spec = importlib.util.spec_from_file_location('lm3', GAME); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m

    def test_the_one_build_is_the_one_the_fix_was_read_on(self):
        self.assertEqual([(r[2], r[3]) for r in BUILDS], [('1.4.0', 'main=79e5950ffa85acf63e28c9aec051eac2')])

    def test_another_main_is_left_alone(self):
        m = self.profile(); rule, = m.MATCH_STUBS['main']; validate_stub(rule)
        t = text()
        with self.assertRaises(MatchError): rule['locate'](Image(bytes(t), len(t), traps=True))   # the game's own fingerprints: not in made-up code
        for name, bad in (('two tables', text(free_table=TABLE + 0x1000)), ('another index register', text(minus_one=0x1280001b))):
            with self.subTest(name):
                _, img, cuts, log = self.rewrite('0100deadbeef6001', bytes.fromhex('55' * 16), bad, source(bad))
                self.assertIn("[RED] stub 'billboard skeleton lookup' left out", log); self.assertNotIn('skeleton', cuts)
                self.assertEqual(struct.unpack_from('<I', img, LOOKUP)[0], 0xb9400008); self.assertEqual(cuts.count('job ring:'), 2)   # the other fix still goes in
        for name, bad, src in (('another store', text(store=0xf9000c08), None), ("the game's fingerprints", t, text(store=0xf9000c08)),   # str x8, [x0, #0x18]
                               ("another worker's function", text(take_first=0xaa0103e0), t), ('another function that puts a batch in', text(put_first=0xaa0103e0), t)):   # mov x0, x1
            with self.subTest(name):
                _, img, cuts, log = self.rewrite('0100deadbeef6002', bytes.fromhex('77' * 16), bad, source(src or bad))
                self.assertIn("[RED] stub 'job ring' left out", log); self.assertNotIn('job ring', cuts); self.assertEqual(cuts.count('billboard skeleton lookup'), 3)
                self.assertEqual(struct.unpack_from('<5I', img, SET_LIMIT), struct.unpack_from('<5I', bad, SET_LIMIT)); self.assertEqual(img[LIMIT:LIMIT + 52], bytes(bad[LIMIT:LIMIT + 52]))
        plain = GAME.read_text(encoding='utf-8')   # neither: one red line, and the image as it was
        _, img, cuts, log = self.rewrite('0100deadbeef6003', bytes.fromhex('88' * 16), t, plain)
        self.assertEqual(log.count('[RED] stub'), 1); self.assertIn('job ring: ', log); self.assertNotIn('function match', cuts)
        self.assertEqual(struct.unpack_from('<I', img, STORE)[0], 0xf9000808)

    def test_the_ring_s_limit_is_ordered(self):
        t = text(); fx, img, cuts, log = self.rewrite('0100deadbeef6004', bytes.fromhex('99' * 16), t, source(t))
        self.assertNotIn('[RED] stub', log); self.assertEqual(cuts.count('job ring:'), 2)
        self.assertIn(f"stub 'job ring': a batch's limit is stored at {STORE:#x} and read at {LOAD:#x}", log)   # the preparation's log says that it is in
        area = int(fx['PATCH_OFF'], 16)
        for at, words in ((STORE, (0x91004009, 0xc89ffd28, RET)), (LOAD, (0x91004108, 0xc8dffd00, RET))):   # add x9, x0, #0x10; stlr x8, [x9]; ret - add x8, x8, #0x10; ldar x0, [x8]; ret
            to = stubs.branch_target(img, at); self.assertGreaterEqual(to, area); self.assertEqual(struct.unpack_from('<3I', img, to), words)
        for a, b in ((SET_LIMIT, STORE), (STORE + 4, STORE + 8), (LIMIT, LOAD), (LOAD + 4, LIMIT + 52)): self.assertEqual(img[a:b], bytes(t[a:b]))   # nothing else of either
        if uc is None: self.skipTest('no unicorn: placed, not replayed')
        from unicorn.arm64_const import UC_ARM64_REG_LR, UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2
        BATCH, LINK, WORKERS, END = 0x500000, 0x501000, 0x502000, 0x503000

        def run(image, start, count=0, **regs):
            e = uc.Uc(uc.UC_ARCH_ARM64, uc.UC_MODE_ARM); e.mem_map(0, 0x1000000); e.mem_write(0, bytes(image))
            e.mem_write(BATCH, struct.pack('<4Q', 1, count, 0x1f00000123, 7)); e.mem_write(LINK + 8, struct.pack('<Q', BATCH)); e.mem_write(WORKERS, struct.pack('<I', 3)); e.mem_write(COUNT, struct.pack('<Q', WORKERS))
            for r, v in ((UC_ARM64_REG_LR, END), (UC_ARM64_REG_X0, regs['x0']), (UC_ARM64_REG_X1, regs.get('x1', 0)), (UC_ARM64_REG_X2, regs.get('x2', 0))): e.reg_write(r, v)
            e.emu_start(start, END, count=100)
            return e.reg_read(UC_ARM64_REG_X0), struct.unpack('<4Q', e.mem_read(BATCH, 32))
        for image in (t, img):   # the game's own words and the placed ones do the same
            self.assertEqual(run(image, SET_LIMIT, x0=BATCH, x1=0xffffffff, x2=0x4a500000420)[1], (1, 0, 0x4a500000420, 7))
            self.assertEqual(run(image, SET_LIMIT, x0=BATCH, x1=2, x2=0x4a500000420)[1], (1, 0, DONE, 7))
            self.assertEqual([run(image, LIMIT, x0=LINK, count=n)[0] for n in (0, 2, 3, 40)], [DONE, DONE, 0x1f00000123, 0x1f00000123])

    def test_placed_and_replayed(self):
        t = text(); fx, img, cuts, log = self.rewrite('0100deadbeef6000', bytes.fromhex('66' * 16), t, source(t))
        self.assertIn(f'matched the function at {FRAME:#x}', log); self.assertNotIn('[RED] stub', log); self.assertNotIn('FPS_STATE_OFF', fx)
        self.assertEqual(cuts.count('billboard skeleton lookup'), 3)
        self.assertGreaterEqual(stubs.branch_target(img, LOOKUP), int(fx['PATCH_OFF'], 16))
        self.assertEqual(struct.unpack_from('<I', img, BNE)[0], 0x54000081)   # b.ne to NOT_FOUND
        if uc is None: self.skipTest('no unicorn: placed, not replayed')
        from unicorn.arm64_const import UC_ARM64_REG_PC, UC_ARM64_REG_SP, UC_ARM64_REG_X0, UC_ARM64_REG_X9, UC_ARM64_REG_X10, UC_ARM64_REG_X16, UC_ARM64_REG_X22
        HANDLE, SKELETON, STACK, slot, gen = 0x500000, 0x510000, 0x520000, 0x123, 0x12b4

        def run(start, handle=HANDLE, held=gen << 17 | slot, now=gen, pointer=SKELETON, bones=7):
            e = uc.Uc(uc.UC_ARCH_ARM64, uc.UC_MODE_ARM); e.mem_map(0, 0x1000000); e.mem_write(0, img)
            e.mem_write(HANDLE, struct.pack('<I', held & 0xffffffff)); e.mem_write(TABLE + slot * 8, struct.pack('<Q', pointer))
            e.mem_write(TABLE + 0xffff8 + slot * 2, struct.pack('<H', now)); e.mem_write(SKELETON + 0x14, struct.pack('<I', bones)); e.mem_write(STACK + 0xf0, struct.pack('<Q', 42))
            for r, v in ((UC_ARM64_REG_X0, handle), (UC_ARM64_REG_SP, STACK), (UC_ARM64_REG_X16, 9), (UC_ARM64_REG_X22, 9)): e.reg_write(r, v)
            ends = (LOOKUP + 0x1c, NEXT, BNE + 0x14)
            e.hook_add(uc.UC_HOOK_CODE, lambda u, a, s, d: u.emu_stop() if a in ends else None)
            e.emu_start(start, 0xfffff0, count=100)   # nZCV is clear at the start: b.ne is taken
            return [e.reg_read(r) for r in (UC_ARM64_REG_PC, UC_ARM64_REG_X9, UC_ARM64_REG_X10, UC_ARM64_REG_X16, UC_ARM64_REG_X22)]
        self.assertEqual(run(LOOKUP), [LOOKUP + 0x1c, SKELETON, 7, 9, 9])   # a good one: on with the search, as the game's own words leave the registers
        for name, kw in (('no handle', {'handle': 0}), ('generation 0', {'held': slot, 'now': 0}), ('freed', {'now': gen + 1}), ('free-list link', {'pointer': 0x247}),
                         ('no pointer', {'pointer': 0}), ('no bones', {'bones': 0})):
            with self.subTest(name):
                got = run(LOOKUP, **kw); self.assertEqual((got[0], got[3], got[4]), (NEXT, 42, 1 << 32))
        got = run(BNE); self.assertEqual((got[0], got[3], got[4]), (NEXT, 42, 1 << 32))   # a bone not found


del stubs.StubRewrite


if __name__ == '__main__':
    unittest.main()
