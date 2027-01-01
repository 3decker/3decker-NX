"""Pokemon Sword and Shield: a file path whose last owner is freeing it is not taken again (dm/games/0100ABF008968000 and 01008DB008C2C000, patches.py MATCH_STUBS).

The made-up module and the list of ways to break it are nxnative's (test_patches.py at c4a7586f, MIT; Hanzhong Qi, pull request #4661). Added here: this app's own rule reader,
the written code run on a processor model, and what happens when the rewriter needs one of the sites itself."""
import importlib.util
import io
import struct
import sys
import types
import unittest
from contextlib import redirect_stdout
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'dm/tools'))
from nso_asm import ADDI, ADRP, B, BEQ, BL, BLR, BR, CBNZW, CMPR, LDRX, STP, STRX, SUBI  # noqa: E402
from nso_match import locate_stub  # noqa: E402

NOP, ret = 0xd503201f, 0xd65f03c0
IDS = ('0100ABF008968000', '01008DB008C2C000')
lookup, ctor, retain, release, destroy, erase, find = 0x100, 0x400, 0x500, 0x600, 0x700, 0x900, 0xc00
table, slot = 0x2200, 0x2140
STUB = 0x1800


def MOVX(rd, rm): return 0xaa0003e0 | rm << 16 | rd


def profile(i):
    spec = importlib.util.spec_from_file_location('patches_' + i, REPO / 'dm/games' / i / 'patches.py')
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def make_fde_image(fns):
    out = bytearray(0x4000)
    struct.pack_into('<I', out, 4, 0x20)
    out[0x20:0x24] = b'MOD0'
    struct.pack_into('<ii', out, 0x30, 0x3000 - 0x20, 0x300c + len(fns) * 8 - 0x20)
    out[0x3000:0x3004] = bytes((1, 0x1b, 3, 0x3b))
    struct.pack_into('<iI', out, 0x3004, 0x3200 - 0x3004, len(fns))
    struct.pack_into('<II', out, 0x3200, 16, 0)
    out[0x3208:0x3211] = b'\x01zR\0\x04\x78\x1e\x01\x1b'
    for i, (s, ws) in enumerate(sorted(fns.items())):
        struct.pack_into('<' + 'I' * len(ws), out, s, *ws)
        fde = 0x3240 + i * 24
        struct.pack_into('<ii', out, 0x300c + i * 8, s - 0x3000, fde - 0x3000)
        struct.pack_into('<IIiI', out, fde, 16, fde + 4 - 0x3200, s - (fde + 8), len(ws) * 4)
    return out


def build(*, base=0x48, bias=8, output=20, node=1, pad=0, duplicate=False, broken=''):
    count = base + bias
    # Both the lookup and the destructor's erase operate under the manager lock.
    def lock(offset):
        return [MOVX(19, 0), ADDI(26, 19, offset), 0xc85fff48, 0xb5000068, 0xc8087f56, CBNZW(8, 12, 0)]

    unlock = [0xc85f7f5f, 0xc808ff5f, CBNZW(8, 8, 0), ret]

    def vcall(method):
        return [0xf8400c08 | base << 12, LDRX(8, 8, method), BLR(8)]

    def lookup_body(start):
        words = [MOVX(output, 8), MOVX(21, 1), *lock(0x60), 0xd284c8a8, 0xf2b08448, 0xf2d39c88, 0xf2f97e48] + [NOP] * pad
        words += [ADDI(22, 19, 0x68), ADDI(1, 31, 8), MOVX(0, 22), STRX(8, 31, 1)]
        words += [BL(start + len(words) * 4, find), LDRX(0, 0), STRX(0, output), 0xb40000a0 + (pad << 5)]
        hit = start + 4 * len(words)
        words += [*vcall(2), NOP] + [NOP] * pad
        words += [MOVX(0, 10 if broken == 'scratch' else 19), MOVX(8, 21), MOVX(23, 0), MOVX(0, 23), MOVX(1, 21)]
        words += [BL(start + len(words) * 4, ctor)]
        words += [MOVX(0, 23), *vcall(2), LDRX(0, output), 0xb40000a0, *vcall(3), STRX(31, output)]
        if broken == 'release branch':
            words[-5] = NOP
        if broken in ('output', 'table register', 'lock register'):
            words.append(MOVX({'output': output, 'table register': 22, 'lock register': 26}[broken], 19))
        if broken == 'hit interior':
            words.append(BEQ(start + len(words) * 4, hit + 4))
        words += [NOP] * pad + [ADDI(1, 31, 8), MOVX(0, 19 if broken == 'other table' else 22), STRX(23, output)]
        words += [BL(start + len(words) * 4, find), STRX(23, 0)]
        words[(hit - start) // 4 + 3] = B(hit + 12, start + len(words) * 4)
        if broken == 'miss':
            words[(hit - start) // 4 - 1] = 0xb4000040  # jumps into the retain call
        return words + unlock

    removal = [MOVX(20, 1), *lock(0x68 if broken == 'lock' else 0x60)]
    first = len(removal) * 4 + 4
    gap = 0 if broken == 'adjacent absent' else pad + 1
    second = first + 16 + gap * 4
    done = second + 16
    for position in (first, second):
        removal += [MOVX(node, 31), LDRX(9, node, 3), CMPR(9, 20), BEQ(position + 8, done) | 1]
        if position == first:
            removal += [NOP] * gap
    removal += [B(second + 12, first + 12), *unlock]
    methods = {
        lookup: lookup_body(lookup), find: [ADDI(0, 20, 24), ret], erase: removal,
        ctor: [MOVX(19, 0), ADRP(9, ctor + 4, slot), LDRX(9, 9, (slot & 0xfff) // 8),
               ADDI(10, 9, 16), 0xb900027f | count << 8, STP(10, 8, 19, 0), ADDI(8, 9, 72), STRX(8, 19, base // 8), ret],
        retain: [ADDI(8, 0, bias), 0x885ffd09, 0x11000529, 0x880afd09, CBNZW(10, 12, 0), ret],
        release: [MOVX(8, 0), SUBI(0, 0, base), ADDI(8, 8, bias), 0x885ffd09, 0x71000529, 0x880afd09,
                  CBNZW(10, 12, 0), 0x54000081, LDRX(8, 0), LDRX(1, 8, 2), BR(1), ret],
        destroy: [MOVX(19, 0), MOVX(1, 19), BL(destroy + 8, erase), ret],
    }
    if duplicate:
        methods[0xe00] = lookup_body(0xe00)
    if broken == 'count':
        methods[release][2] = ADDI(8, 8, bias + 4)
    if broken == 'node':
        methods[find][0] = ADDI(0, 20, 32)
    if broken == 'init':
        methods[ctor][4] = NOP
    if broken == 'clobber':
        methods[ctor].insert(6, MOVX(9, 21))
    if broken == 'unlink':
        methods[destroy][2] = BL(destroy + 8, find)
    if broken == 'wrong owner':
        methods[destroy][1:3] = [MOVX(19, 8), MOVX(1, 19), BL(destroy + 12, erase)]
    if broken == 'rejoin':
        removal[second // 4 + 3] = B(second + 12, first + 8)
    image = make_fde_image(methods)
    struct.pack_into('<q', image, table + 56, -base)
    struct.pack_into('<i', image, 0x24, 0x2400 - 0x20)
    relocs = [(slot, table), (table + 32, destroy), (table + 88, retain), (table + 96, release)]
    struct.pack_into('<6Q', image, 0x2400, 7, 0x2600, 8, len(relocs) * 24, 0, 0)
    for index, (address, target) in enumerate(relocs):
        if broken == ('table', 'destroy', 'retain', 'release')[index]:
            target = 0
        struct.pack_into('<QQQ', image, 0x2600 + index * 24, address, 1027, target)
    return image


def write(rule, start, others, image, refuse=None):
    """The image with the rule's stub in it, as patch_nso.py writes it"""
    out, emitted = bytearray(image), []

    def site(off, orig):
        assert off != refuse, f'frame step site is a rewrite site {off:#x}'
        assert image[off:off + len(orig) // 2] == bytes.fromhex(orig), hex(off)
    ctx = types.SimpleNamespace(base=start, others=others, here=lambda: STUB + 4 * len(emitted), emit=emitted.append, site=site,
                                put=lambda off, words, why: struct.pack_into(f'<{len(words)}I', out, off, *words))
    rule['stub'](ctx)
    struct.pack_into(f'<{len(emitted)}I', out, STUB, *emitted)
    return out, emitted


class InternedPaths(unittest.TestCase):
    def locate(self, image, said=None):
        return locate_stub(image, 0x2000, self.rules, report=(said if said is not None else []).append)

    @classmethod
    def setUpClass(cls):
        cls.mods = [profile(i) for i in IDS]
        cls.rules = cls.mods[0].MATCH_STUBS['main']

    def test_both_games_have_the_same_code(self):
        part = [(REPO / 'dm/games' / i / 'patches.py').read_text(encoding='utf-8').split('# ---- shared with the other game ----')[1].split('# ---- end of the shared code ----')[0] for i in IDS]
        self.assertEqual(*part)
        for m in self.mods: self.assertEqual([r['name'] for r in m.MATCH_STUBS['main']], [m._NAME])

    def test_found_by_structure_alone(self):
        for base, bias, output, node, pad in ((0x48, 8, 20, 1, 0), (0x60, 12, 25, 3, 5)):
            with self.subTest(base=base):
                _, start, others = self.locate(build(base=base, bias=bias, output=output, node=node, pad=pad))
                self.assertEqual((start, others), (lookup, {'erase': erase}))

    def test_anything_unproven_writes_nothing(self):
        self.assertIsNone(self.locate(build(duplicate=True)))
        for broken in ('table', 'retain', 'release', 'destroy', 'count', 'init', 'clobber', 'unlink', 'lock', 'rejoin', 'miss', 'node', 'release branch', 'output',
                       'table register', 'lock register', 'other table', 'scratch', 'wrong owner', 'hit interior', 'adjacent absent'):
            with self.subTest(broken=broken):
                said = []
                self.assertIsNone(self.locate(build(broken=broken), said))
                self.assertTrue(said[-1].startswith('[RED] stub'), said)

    def test_a_site_the_rewriter_needs_leaves_the_rule_out(self):
        image = build(); rule, start, others = self.locate(image)
        out, _ = write(rule, start, others, image)
        for off in [o for o in range(0, 0x1000, 4) if out[o:o + 4] != image[o:o + 4]]:
            if off == erase + self.erase_compare(out, image) + 4: continue   # the second word of one site
            with self.subTest(off=hex(off)), redirect_stdout(io.StringIO()) as said:
                same, emitted = write(rule, start, others, image, refuse=off)
                self.assertEqual((same, emitted), (image, []))
                self.assertIn('[RED]', said.getvalue())

    def erase_compare(self, out, image):
        return min(o for o in range(erase, 0xc00, 4) if out[o:o + 4] != image[o:o + 4]) - erase

    def test_run(self):
        """A live path is counted up once; a dead one is not touched and the lookup goes on as for a path that is not there; the old owner's removal finds another path, or none"""
        try: from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE
        except ImportError: self.skipTest('no unicorn')
        from unicorn import arm64_const as r
        image = build(); rule, start, others = self.locate(image); out, emitted = write(rule, start, others, image)
        hit = next(o for o in range(lookup, ctor, 4) if out[o:o + 4] != image[o:o + 4]); cut = erase + self.erase_compare(out, image)
        X = [getattr(r, f'UC_ARM64_REG_X{n}') for n in range(29)]
        PATH, OUT, NODE = 0x8000, 0x9000, 0xa000

        def run(pc, stops, regs, mem):
            u = Uc(UC_ARCH_ARM64, UC_MODE_ARM); u.mem_map(0, 0x10000); u.mem_write(0, bytes(out))
            for a, v in mem.items(): u.mem_write(a, struct.pack('<Q', v))
            for n, v in regs.items(): u.reg_write(X[n], v)
            end = []
            u.hook_add(UC_HOOK_CODE, lambda uc, a, size, _: (end.append(a), uc.emu_stop()) if a in stops else None)
            u.emu_start(pc, 0xfff0, count=200)
            return end[0], u
        unlock = hit + 12; miss = hit + 16
        for count, stop in ((1, unlock), (7, unlock), (0, miss)):
            with self.subTest(count=count):
                end, u = run(hit, {unlock, miss}, {0: PATH, 20: OUT}, {PATH + 0x50: count, OUT: PATH})
                self.assertEqual(end, stop)
                self.assertEqual(struct.unpack('<I', u.mem_read(PATH + 0x50, 4))[0], count + 1 if count else 0)
                self.assertEqual(struct.unpack('<Q', u.mem_read(OUT, 8))[0], PATH if count else 0, 'the borrowed result is cleared on the way to the miss')
        done = [o for o in range(cut, 0xc00, 4) if struct.unpack_from('<I', out, o)[0] == 0xc85f7f5f][0]   # the unlock loop's load
        second = [o for o in range(cut + 8, 0xc00, 4) if out[o:o + 4] != image[o:o + 4]][0]
        unlink = cut + 12
        for node, owner, stop in ((0, PATH, done), (NODE, PATH, unlink), (NODE, PATH + 0x100, done)):
            with self.subTest(node=node, owner=owner):
                end, _ = run(cut, {done, unlink}, {1: node, 20: owner, 26: 0xb000}, {NODE + 24: PATH})
                self.assertEqual(end, stop)
        self.assertEqual(run(second, {done}, {26: 0xb000}, {})[0], done)


if __name__ == '__main__':
    unittest.main()
