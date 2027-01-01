#!/usr/bin/env python3
"""A compute shader's image handle loaded from a uniform buffer's address (c[0] + 0x210) is resolved to that buffer's word with the job's uniform_handles, and only with it
(BindlessElimination.cs UniformHandleWord; the profile key shader_uniform_handles). A synthetic shader, no game file. Needs DMSH_TEST_XLATE (dmsh_xlate) or a dotnet on PATH"""
import json, os, re, shutil, struct, subprocess, sys, tempfile, unittest
from pathlib import Path

DM = Path(__file__).resolve().parents[2]
RYU = DM / 'third_party/ryujinx/src/Ryujinx.Graphics.Shader'
DLL = DM / 'gfx/tools/dmsh_xlate_bin/dmsh_xlate.dll'
XLATE = [os.environ['DMSH_TEST_XLATE']] if os.environ.get('DMSH_TEST_XLATE') else [shutil.which('dotnet'), '--roll-forward', 'Major', str(DLL)] if shutil.which('dotnet') else None


def shader(slot=0, word=8):
    table = (RYU / 'Decoders/InstTable.cs').read_text(encoding='utf-8-sig')
    def base(name): return int(re.search(r'Add\("([01x]{64})", InstName\.' + name + r'\s*,', table)[1].replace('x', '0'), 2)
    def mov(reg, value): return base('Mov32i') | value << 20 | 7 << 16 | 15 << 12 | reg
    code = [mov(0, 0), mov(1, 0), mov(3, 1),
            base('Ldc') | 5 << 48 | (0x210 + 16 * slot) << 20 | 7 << 16 | 255 << 8 | 4]   # LDC.64 R4, c[0][0x210 + 16 slot]: the uniform buffer's address
    code += [base('Ldg') | 4 << 48 | 1 << 45 | 4 * word << 20 | 7 << 16 | 4 << 8 | 4,   # LDG.E R4, [R4 + 4 word]: the handle
             base('SuredB') | 4 << 39 | 2 << 33 | 2 << 24 | 7 << 16 | 3,                # SURED.B.ADD.U32 on a 2D image
             base('Exit') | 7 << 16 | 15]
    words = []
    for i, c in enumerate(code):
        if i % 3 == 0: words.append(0)   # Maxwell's scheduling word
        words.append(c)
    return struct.pack('<%dQ' % len(words), *words)


@unittest.skipUnless(XLATE, 'set DMSH_TEST_XLATE to the offline translator, or put dotnet on PATH')
class UniformHandles(unittest.TestCase):
    def run_job(self, code, **extra):
        with tempfile.TemporaryDirectory(prefix='uniform_handles_') as d:
            work = Path(d); (work / 'k.bin').write_bytes(code)
            (work / 'jobs.json').write_text(json.dumps([dict(key='k', stage='cs', code=str(work / 'k.bin'), tex={}, img={}, attr={}, fout={}, local=[1, 1, 1], debug=True, **extra)]))
            r = subprocess.run([*XLATE, str(work / 'jobs.json'), d], capture_output=True, text=True)
            spv = work / 'k.spv'
            return r.stdout + r.stderr, spv.read_bytes() if spv.exists() else None

    def test_only_with_the_key(self):
        for align in ({}, {'ssbo_align': 64}):   # the Mac's exact binding, and Android's aligned one
            with self.subTest(align=align):
                log, spv = self.run_job(shader(), **align)
                self.assertIsNone(spv, log); self.assertIn('statically resolved', log)
                log, spv = self.run_job(shader(), uniform_handles=True, **align)
                self.assertIsNotNone(spv, log)

    def test_the_word_names_the_image(self):
        out = {(s, w): self.run_job(shader(s, w), uniform_handles=True, ssbo_align=64) for s, w in ((0, 8), (0, 9), (1, 8))}
        names = {k: set(re.findall(rb'cp_i_[0-9A-Za-z_]+', v[1] or b'')) for k, v in out.items()}
        self.assertTrue(all(names.values()), out)
        self.assertEqual(len({frozenset(n) for n in names.values()}), 3, names)   # another word or another uniform buffer is another image

    def test_a_job_without_such_a_load_is_the_same(self):
        plain = struct.pack('<2Q', 0, 0xe30000000007000f)
        self.assertEqual(self.run_job(plain)[1], self.run_job(plain, uniform_handles=True)[1])


def ampere(op, rd=255, ra=255, *fields):
    """One Switch 2 (Ampere) instruction with its unconditional predicate and a plain scheduling word"""
    sys.path.insert(0, str(DM / 'gfx/tests'))
    from test_dmsh_indexed_interp import ampere_inst
    return ampere_inst(op, rd, ra, fields)


@unittest.skipUnless(XLATE, 'set DMSH_TEST_XLATE to the offline translator, or put dotnet on PATH')
class Switch2Forms(unittest.TestCase):
    """The forms Unreal Engine 4 has on the Switch 2. Stellar Blade keeps the handle's offset in the shader's own constants, c[1]: by asterwake's count (742896d0) 11,765 of its 13,011
    compute shaders need that one. 111 more park the slot's address in local or shared memory first (0392e47e): the key's value spilled (the job's spilled_handles) follows those"""
    SLOT = 1

    def images(self, body, **extra):
        spv, log = self.translate(body, **extra)
        return (set(re.findall(rb'cp_i[0-9a-z]*_cb\d+_[0-9a-f]+', spv)) if spv else None), log

    def module(self, body, **extra): return self.translate(body, **extra)[0]

    def translate(self, body, **extra):
        code = ampere(0xab9, 4, 255, (38, 16, 0x10 + 16 * self.SLOT), (73, 3, 5)) + body + ampere(0x94d, 255, 255, (87, 3, 7))   # ULDC.64 UR4, c[0][the slot's entry] ... EXIT
        with tempfile.TemporaryDirectory(prefix='uniform_handles_') as d:
            work = Path(d); (work / 'k.bin').write_bytes(code)
            (work / 'jobs.json').write_text(json.dumps([dict(key='k', stage='cs', arch='sm86', code=str(work / 'k.bin'), tex={}, img={}, attr={}, fout={}, local=[8, 8, 1], shared=64, debug=True,
                                                             ssbo_align=64, nvn2_cs=[2, 0, 0, 0x30, 0, 0, 0, 0], c1=struct.pack('<2I', 0x40, 0).hex(), **extra)]))
            r = subprocess.run([*XLATE, str(work / 'jobs.json'), d], capture_output=True, text=True)
            spv = work / 'k.spv'
            return spv.read_bytes() if spv.exists() else None, r.stdout + r.stderr

    # LDG R12, [UR4 + 0x20]; R6 = c[1][0] (0x40), LDG R12, [R6 + UR4 - 0x20]: the same word of the slot's buffer
    PLAIN = property(lambda _: ampere(0x981, 12, 255, (32, 6, 4), (40, 24, 0x20), (72, 1, 1), (73, 3, 4), (91, 1, 1)))
    OWN_CONSTANT = property(lambda _: ampere(0xa02, 6, 0, (38, 16, 0), (54, 5, 1), (72, 4, 15)) + ampere(0x981, 12, 6, (32, 6, 4), (40, 24, -0x20 & 0xffffff), (72, 1, 1), (73, 3, 4), (91, 1, 1)))

    def test_the_offset_in_the_shaders_own_constants(self):
        atomic = [ampere(0x394, 8, 2, (32, 8, 4), (64, 8, 12), (61, 3, dim), (81, 3, 7)) for dim in (1, 3)]   # on a buffer, on a 2D image
        store = [ampere(0x99c, 0, 2, (32, 8, 4), (64, 8, 12), (61, 3, dim), (72, 4, 15), (81, 3, 7)) for dim in (1, 3)]
        want = b'cp_i_cb%d_8' % (3 + self.SLOT)
        for load in (self.PLAIN, self.OWN_CONSTANT):
            for op in atomic + store:
                with self.subTest(own=load != self.PLAIN, op=op[:2].hex()):
                    names, log = self.images(load + op, uniform_handles=True)
                    self.assertEqual(names, {want}, log)
                    self.assertNotEqual(self.images(load + op)[0], {want})   # without the key: as before

    def parked(self, put, get, between=b''):
        """R12 = the word at + 0x20 of the slot's address, which was parked in a place other values use before and after (STL / STS, LDL / LDS)"""
        entry = lambda reg, word: ampere(0xa02, reg, 0, (38, 16, 0x10 + 16 * self.SLOT + 4 * word), (72, 4, 15))
        load = lambda reg, place: ampere(get, reg, 255, (40, 24, place), (73, 3, 4))
        return (entry(6, 0) + entry(7, 1) + self.spill(put, 2, 0) + load(8, 0) + self.spill(put, 6, 0) + self.spill(put, 7, 4) + between + load(6, 0) + load(7, 4) + self.spill(put, 3, 0)
                + ampere(0x381, 12, 6, (40, 24, 0x20), (72, 1, 1), (73, 3, 4)))

    def spill(self, put, reg, place): return ampere(put, 255, 255, (32, 8, reg), (40, 24, place), (73, 3, 4))

    ATOMIC = property(lambda _: ampere(0x394, 8, 2, (32, 8, 4), (64, 8, 12), (61, 3, 3), (81, 3, 7)))
    STORE = property(lambda _: ampere(0x99c, 0, 2, (32, 8, 4), (64, 8, 12), (61, 3, 3), (72, 4, 15), (81, 3, 7)))

    def test_an_address_parked_in_memory(self):
        want = {b'cp_i_cb%d_8' % (3 + self.SLOT)}
        for name, put, get in (('local', 0x387, 0x983), ('shared', 0x388, 0x984)):
            for op in (self.ATOMIC, self.STORE):
                with self.subTest(name, op=op[:2].hex()):
                    names, log = self.images(self.parked(put, get) + op, uniform_handles=True, spilled_handles=True)
                    self.assertEqual(names, want, log)
                    self.assertNotEqual(self.images(self.parked(put, get) + op, uniform_handles=True)[0], want)   # on: as before

    def test_a_parked_address_that_may_be_overwritten_is_not_guessed(self):
        test = ampere(0x919, 20, 255, (72, 8, 0x21)) + ampere(0x80c, 0, 20, (32, 32, 5), (68, 3, 7), (76, 3, 1), (84, 3, 7), (87, 3, 7))   # P0 = a comparison with the group's number
        guarded = (int.from_bytes(self.spill(0x387, 20, 0), 'little') & ~(7 << 12)).to_bytes(16, 'little')   # @P0 STL
        names, log = self.images(self.parked(0x387, 0x983, test + guarded) + self.STORE, uniform_handles=True, spilled_handles=True)
        self.assertIsNotNone(names, log)
        self.assertNotIn(b'cp_i_cb%d_8' % (3 + self.SLOT), names)

    def test_a_shader_without_a_parked_address_is_the_same(self):
        for load in (self.PLAIN, self.OWN_CONSTANT):
            for op in (self.ATOMIC, self.STORE):
                on, spilled = (self.module(load + op, uniform_handles=True, **extra) for extra in ({}, {'spilled_handles': True}))
                self.assertIsNotNone(on); self.assertEqual(on, spilled)


class OnlyTheGamesThatAsk(unittest.TestCase):
    """A game that turns the key on is prepared again, so each one here is a decision. The key is an input of that game's library alone (dmsh_chain.py profile_rows); the version
    every game shares does not move with it"""
    def test_which_games_have_it_on(self):
        on = {p.parent.name for p in (DM / 'games').glob('*/game.tsv') if re.search(r'^shader_uniform_handles\t(?:on|spilled)\b', p.read_text(encoding='utf-8'), re.M)}
        self.assertEqual(on, {'040091C0232EE000', '0400341027E14000'})   # Persona 3 Reload, Stellar Blade

    def test_the_shared_version_does_not_read_profiles(self):
        sys.path.insert(0, str(DM / 'gfx/tools'))
        import dmsh_chain
        self.assertFalse([f for f in dmsh_chain.FILES if 'games/' in f])
        rows = type('G', (), {'rows': [('name', ['x']), ('shader_uniform_handles', ['on'])]})
        self.assertEqual(dmsh_chain.profile_rows(rows), b'shader_uniform_handles\ton\n')


if __name__ == '__main__':
    unittest.main()
