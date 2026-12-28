#!/usr/bin/env python3
"""3DECKER-NX: the code patches of the profiles brought on 2026-12-28, on made-up code: Skyrim, GRIME II and Atelier Lydie & Suelle DX. No game file is used, and a
wrong word anywhere writes nothing. Run: python3 dm/tools/tests/test_code_fixes_193.py"""
import struct
import sys
import types
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'dm/tools'))
import nso_match   # noqa: E402
from nso_asm import ADRP, B, LDRX, SUBI   # noqa: E402


def rules(title): return nso_match.load_patch_file(str(ROOT / 'dm/games' / title / 'patches.py'))['MATCH_STUBS']['main']


class Module:   # what a locator reads of nso_match.Image
    def __init__(self, words, functions): self.image, self.text_end, self.functions = struct.pack(f'<{len(words)}I', *words), 4 * len(words), functions


class Ctx(types.SimpleNamespace):   # patch_nso.py's stub ctx, the patch area at 0x100000
    def __init__(self, image, base, found):
        super().__init__(base=base, found=found, words=[], puts={}, image=image)
    def here(self): return 0x100000 + 4 * len(self.words)
    def emit(self, w): self.words.append(w)
    def site(self, off, orig):
        assert self.image is None or self.image[off:off + len(orig) // 2] == bytes.fromhex(orig), hex(off)
    def put(self, off, words, why): self.puts[off] = words


class LydieSuelle(unittest.TestCase):
    CODE = [0x710f9c1f, 0x540001a1, 0xbd402260, 0x1e2e1001, 0x1e212000, 0x540000a5, ADRP(8, 0, 0x5000), 0xf9400108, 0x39400108, 0x35000108, 0xf9401660, 0x320007e8, 0xb9001a68]

    def module(self, code): return Module([0xd503201f] * 4 + code + [0xd65f03c0], {0: 4 * (5 + len(code))})

    def test_one_word(self):
        rule, = rules('01001A5014220000'); m = self.module(self.CODE)
        at, found, others = rule['locate'](m)
        self.assertEqual((at, found, others), (0, {'site': 0x34, 'orig': '08010035'}, {}))
        c = Ctx(m.image, at, found); rule['stub'](c)
        self.assertEqual((c.puts, c.words), ({0x34: [0xd503201f]}, []))

    def test_any_other_word_writes_nothing(self):
        rule, = rules('01001A5014220000')
        for i in range(len(self.CODE)):
            code = list(self.CODE); code[i] ^= 1 << (28 if i == 6 else 29)   # word 6: the adrp, whose bit 29 is part of its page
            with self.subTest(i=i), self.assertRaises(nso_match.MatchError): rule['locate'](self.module(code))
        with self.assertRaises(nso_match.MatchError): rule['locate'](Module([0xd503201f] * 2 + self.CODE * 2, {0: 4 * (2 + 2 * len(self.CODE))}))


class Skyrim(unittest.TestCase):
    def module(self, update):
        words = [0] * 0x1000; words[0x100] = SUBI(31, 31, 0x60 if update else 0x50)   # the listener at 0x400
        ref = 0x800 + (0x88 if update else 0x84); words[ref // 4:ref // 4 + 2] = [ADRP(8, ref, 0x3000), LDRX(8, 8, 0x40)]   # its GOT slot 0x3200
        words[0xc10 // 4:0xc10 // 4 + 2] = [ADRP(9, 0xc10, 0x2000), 0x91004129]   # adrp + add x9, x9, #0x10
        m = Module(words, {}); m.locate = lambda size, fps: 0x400 if size < 1000 and size > 800 else 0x800 if size > 6000 else 0xc00
        return m

    def test_both_builds(self):
        for rule, update in zip(rules('01000A10041EA000'), (False, True)):
            m = self.module(update); at, found, others = rule['locate'](m)
            self.assertEqual((at, found, others), (0x400, {'file_io_slot': 0x3200, 'input_thread': 0x2010 + (0x490 if update else 0x498)}, {}))
            c = Ctx(m.image, at, found); rule['stub'](c)
            self.assertEqual(c.puts, {0x400: [B(0x400, 0x100000)]})
            self.assertEqual((len(c.words), c.words[2], c.words[11], c.words[-1]), (15, LDRX(9, 9, 0x40), m_word(m, 0x400), 0xd65f03c0))
            self.assertEqual(c.words[12], B(0x100000 + 48, 0x404))

    def test_code_that_makes_no_address(self):
        m = self.module(True); m.image = m.image[:0xc14] + bytes(4) + m.image[0xc18:]
        with self.assertRaises(nso_match.MatchError): rules('01000A10041EA000')[1]['locate'](m)


def m_word(m, at): return struct.unpack_from('<I', m.image, at)[0]


class GrimeII(unittest.TestCase):
    def test_the_stub(self):
        rule, = rules('010003402954C000'); f = dict(rule['reviewed'][0], slot=0x800000); base = 0x2d30c80
        c = Ctx(None, base, f); rule['stub'](c)
        load, resume = base + f['load_delta'], base + f['resume_delta']
        self.assertEqual(c.puts, {load: [B(load, 0x100000)], resume: [B(resume, 0x100000 + 40)]})
        self.assertEqual(c.words[0], 0xaa1f03e0)   # mov x0, xzr
        self.assertEqual(c.words[9], B(0x100000 + 36, load + 4)); self.assertEqual(c.words[12], 0x7100151f)   # the original cmp w8, #5
        self.assertEqual(c.words[15], B(0x100000 + 60, 0x100000 + 12))

    def test_other_code_writes_nothing(self):
        rule, = rules('010003402954C000')
        with self.assertRaises(nso_match.MatchError): rule['locate'](Module([0xd503201f] * 64, {0: 256}))


if __name__ == '__main__': unittest.main()
