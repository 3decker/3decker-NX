"""dm/tools/a32t: the Thumb code of a 32-bit module. Each kind of instruction, and a program whose A32 and Thumb-2 parts call each other, run in Unicorn's
ARM and, translated, in its ARM64 (skipped without Unicorn: PC test bench only); and what the other 32-bit games keep: the a32 translator's own output."""
import collections
import random
import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
import a32_diff as D   # noqa: E402
import a32_fixture as fx   # noqa: E402
import nso   # noqa: E402
from a32 import a64 as A   # noqa: E402
from a32 import ctx as C   # noqa: E402
from a32.ctx import Exit   # noqa: E402
from a32.module import EXIT_QUAD, JUMP_QUAD, rebase, translate_module   # noqa: E402
from a32.translate import Block, EMITTERS   # noqa: E402
from a32t import discover, module, thumb   # noqa: E402

PROG = bytes.fromhex(   # a32_thumb_prog.s, at fx.CODE
    'f0412de90040a0e10050a0e30060a0e30600a0e10410a0e1100000fae55320e0016086e20c0056e3f8ffff3a0c309fe50400a0e133ff2fe1050020e0f081bde8e30100008001'
    '80e0050040e21eff2fe110402de9570000fa640080e21080bde8b0b50c460b2800f29680dfe800f0060f171b1f34475f636771870020013424b10019013c04b900e0f9e7b0bd'
    '042ca6bfa4f103008000c4f15a00b0bd2046fff7d2efb0bd204600f07cf8b0bd04f00700032880f070800ff2e401d1e810f0112068e041f23420caf6cd3000f063b86ff0ff10'
    'bde8b08084b001ad6fea0401e5e8014175e901100391bdf80c1000ebc10095f9011060ea010004b0b0bd00ee104ab8eec00af0ee040a20ee200abaff8006bdeec00a10ee100a'
    'a2ee104b88ff124a14ef154b14ee101a4840b0bd2046fff790efb0bd204600f043f8b0bd034b7b4420469847bde8b04000f036b87700000082b001945de8010f03304de80101'
    '0029f8d10198dde87f15bff32f8f401b08bf014802b0b0bd00bffeca0d60c4f3440064f30a20b0fbf4f101fb140000b2e10700d24042b0bd4ff0ff30fbe700000200080010b5'
    '040005d00138fff7faff6043013010bd012010bd00b580ea401000bd784700bf090040e21eff2fe1')
PTR, FACT, LEAF2 = 0x80, 0x1E2, 0x1F8   # the word with fact's address (a relative relocation), two of its functions
G, STACK, HOST, CTX, STUB, LR = 0x100000, 0x800000, 0x4000000, 0x7000000, 0x7100000, 0xFFF00000


def program():
    raw, _ = fx.module(struct.unpack(f'<{len(PROG) // 4}I', PROG), symbols=[('main', fx.CODE, True)], relocs=[(PTR, fx.R_ARM_RELATIVE, 0)])
    return raw


class Decode(unittest.TestCase):
    def op(self, *h, at=0x1000, in_it=False):
        return thumb.decode(bytes(at) + struct.pack(f'<{len(h)}H', *h) + bytes(4), at, in_it)

    def test_immediates(self):
        self.assertEqual(thumb.expand_imm(0x0AB), {'v': 0xAB, 'r': 0})
        self.assertEqual(thumb.expand_imm(0x1AB), {'v': 0x00AB00AB, 'r': 0})
        self.assertEqual(thumb.expand_imm(0x2AB), {'v': 0xAB00AB00, 'r': 0})
        self.assertEqual(thumb.expand_imm(0x3AB), {'v': 0xABABABAB, 'r': 0})
        self.assertEqual(thumb.expand_imm(0x4FF), {'v': 0x7F800000, 'r': 16})   # 0xff ror 9
        self.assertEqual(thumb.expand_imm(0xF80), {'v': 0x00000100, 'r': 16})   # 0x80 ror 31

    def test_it_conditions(self):
        self.assertEqual(thumb.it_conds(0xBF08), [0])                 # it eq
        self.assertEqual(thumb.it_conds(0xBFA6), [10, 10, 11])        # itte ge
        self.assertEqual(thumb.it_conds(0xBF11), [1, 0, 0, 0])        # iteee ne

    def test_branches(self):
        self.assertEqual(self.op(0xF7FF, 0xEFD2).f['to'], 0x1000 + 4 - 0x5C)          # blx, to a word
        self.assertEqual(self.op(0xF7FF, 0xEFD2, at=0x1002).f['to'], 0x1004 - 0x5C)   # its base is the pc's word
        self.assertEqual(self.op(0xF000, 0xF87C).f['to'], 0x1000 + 4 + 0xF8)
        self.assertEqual(self.op(0xD1F8).f, {'c': 1, 'to': 0x1000 + 4 - 0x10})
        self.assertEqual(self.op(0xF080, 0x8070).f, {'c': 2, 'to': 0x1000 + 4 + 0xE0})

    def test_the_flags_inside_an_it_block(self):
        self.assertEqual(self.op(0x0080).f['S'], 1)
        self.assertEqual(self.op(0x0080, in_it=True).f['S'], 0)

    def test_simd_words(self):
        self.assertEqual((thumb.to_arm(0xFFBA0680), thumb.to_arm(0xEF144B15), thumb.to_arm(0xF9610A0F), thumb.to_arm(0xEE200A20)),
                         (0xF3BA0680, 0xF2144B15, 0xF4610A0F, 0xEE200A20))

    def test_every_word_decodes_to_something(self):
        rng = random.Random(4)
        for h in range(0x10000): self.assertIsInstance(self.op(h, rng.getrandbits(16)).name, str)
        self.assertEqual(self.op(0xDE00).name, 'thumb_udf')
        self.assertEqual(self.op(0xB600).name, 'thumb_undef')


class Module(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = nso.load(program(), 'fixture')
        cls.img = bytes(cls.m.image)
        cls.res = module.translate(cls.img, cls.m.segments)

    def test_all_of_it_is_found_and_translated(self):
        self.assertEqual((self.res.undefs, self.res.unbounded, self.res.tr.undefs), ([], [], []))
        at = {a for a, _ in self.res.entries}
        self.assertLessEqual({0xA0, FACT, LEAF2, 0x200}, at)
        self.assertIn(0x90, self.res.tr.report.reached)   # A32 code that only Thumb code calls
        self.assertNotIn(0x1DC, at)                       # tbh's table

    def test_the_list_behind_the_code(self):   # what dm/host/a32/a32_rt.c reads
        code = self.res.tr.code
        n, zero = struct.unpack_from('<II', code, len(code) - 16)
        self.assertEqual((n, zero, code[-8:]), (len(self.res.entries), 0, module.MAGIC))
        self.assertEqual(list(struct.iter_unpack('<II', code[-16 - 8 * n:-16])), [(a | 1, c) for a, c in self.res.entries])
        for w in struct.unpack('<II', module.MAGIC): self.assertEqual((w >> 31, w >> 25 & 15), (0, 0))   # not an A64 instruction

    def test_a_call_from_a32_code_goes_straight_there(self):
        tr, entries = self.res.tr, dict(self.res.entries)
        host = struct.unpack_from('<I', tr.table, 0x58)[0]   # blx pieces
        w, = struct.unpack_from('<I', tr.code, host + 8)
        self.assertEqual(w, A.b(host + 8, entries[0xA0]))
        self.assertNotIn(host + 8, tr.relocs)                # the loader must not rebase a branch
        self.assertIn(host, tr.relocs)

    def test_the_a32_translation_is_as_without_it(self):
        plain = translate_module(self.img, self.m.segments)
        self.assertEqual([k for k in EMITTERS if k.startswith(('v8_VRINT', 'thumb_'))], [])   # what a32t adds is gone after it
        self.assertEqual(struct.unpack('<II', plain.code[-8:]) == struct.unpack('<II', module.MAGIC), False)

    def test_a_module_without_thumb_code_is_a32s_own(self):
        raw, _ = fx.module([0xE3A00007, 0xE12FFF1E], symbols=[('f', fx.CODE, True)])
        m = nso.load(raw, 'fixture')
        self.assertEqual(module.translate(bytes(m.image), m.segments).tr, translate_module(bytes(m.image), m.segments))

    def test_a_literal_like_a_call_needs_a_prologue(self):
        code = [0xE12FFF1E, 0xFA000000, 0x46C046C0, 0x47704770]   # bx lr; a word that reads as blx to the last one, which does not save lr
        raw, _ = fx.module(code, symbols=[('f', fx.CODE, True)])
        m = nso.load(raw, 'fixture')
        self.assertEqual(module.translate(bytes(m.image), m.segments).entries, [])

    def test_the_tool_writes_the_files(self):
        import a32t.__main__ as tool
        import contextlib
        import io
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'main'; p.write_bytes(program())
            with contextlib.redirect_stdout(io.StringIO()) as out: tool.main(['a32t', str(p), d])
            self.assertIn('progress 980 1000 write', out.getvalue())
            self.assertEqual((p.parent / 'main.a32code').read_bytes()[32:32 + len(self.res.tr.code)], self.res.tr.code)
            self.assertTrue((p.parent / 'main.a32image').is_file() and (p.parent / 'main.a32table').is_file())
            self.assertIn(f'thumb_entries\t{len(self.res.entries)}', (p.parent / 'main.a32.log').read_text(encoding='utf-8'))


@unittest.skipIf(D.U is None, 'Unicorn is not installed (PC test bench only)')
class Run(unittest.TestCase):
    def a32(self, img, n):
        U, UA = D.U, D.UA
        u = U.Uc(U.UC_ARCH_ARM, U.UC_MODE_ARM); u.ctl_set_cpu_model(UA.UC_CPU_ARM_MAX)
        u.mem_map(G, len(img)); u.mem_write(G, img); u.mem_map(STACK, 0x10000)
        for r, v in ((UA.UC_ARM_REG_CPSR, 0x10), (UA.UC_ARM_REG_FPEXC, 1 << 30), (UA.UC_ARM_REG_R0, n), (UA.UC_ARM_REG_SP, STACK + 0x10000), (UA.UC_ARM_REG_LR, LR)): u.reg_write(r, v)
        u.emu_start(G + fx.CODE, LR, count=1000000)
        return u.reg_read(UA.UC_ARM_REG_R0), u.reg_read(UA.UC_ARM_REG_SP)

    def a64(self, img, res, n):
        U, U64 = D.U, D.U64
        u = U.Uc(U.UC_ARCH_ARM64, U.UC_MODE_ARM)
        code = bytearray(res.tr.code); rebase(code, res.tr.relocs, G)
        struct.pack_into('<Q', code, EXIT_QUAD, STUB); struct.pack_into('<Q', code, JUMP_QUAD, STUB + 0x100)
        for at, b in ((G, img), (HOST, bytes(code) + bytes(-len(code) % 0x1000)), (CTX, bytes(0x1000)), (STUB, bytes(0x1000)), (STACK, bytes(0x10000))):
            u.mem_map(at, len(b)); u.mem_write(at, b)
        u.mem_write(STUB, struct.pack('<I', A.brk(0xA32)))
        u.mem_write(STUB + 0x100, struct.pack('<4I', A.str_imm(15, 28, C.NEXT_PC), A.movz(16, int(Exit.LOOKUP)), A.str_imm(16, 28, C.EXIT_REASON), A.b(STUB + 0x10C, STUB)))
        for r, v in ((U64.UC_ARM64_REG_X0, n), (U64.UC_ARM64_REG_X13, STACK + 0x10000), (U64.UC_ARM64_REG_X14, LR), (U64.UC_ARM64_REG_X28, CTX)): u.reg_write(r, v)
        table, odd, pc = struct.unpack(f'<{len(res.tr.table) // 4}I', res.tr.table), {a | 1: c for a, c in res.entries}, G + fx.CODE
        while pc != LR:
            off = odd.get(pc - G) if pc & 1 else table[(pc - G) // 4]
            self.assertTrue(off, f'no translation for {pc - G:#x}')
            u.emu_start(HOST + off, STUB, count=1000000)
            reason, arg, pc = struct.unpack('<III', bytes(u.mem_read(CTX + C.EXIT_REASON, 12)))
            self.assertEqual(reason, Exit.LOOKUP, f'exit {reason} {arg:#x} at {pc - G:#x}')
        return u.reg_read(U64.UC_ARM64_REG_X0), u.reg_read(U64.UC_ARM64_REG_X13)

    def test_the_program(self):
        m = nso.load(program(), 'fixture')
        res = module.translate(bytes(m.image), m.segments)
        img = bytearray(m.image) + bytes(-len(m.image) % 0x1000)
        struct.pack_into('<I', img, PTR, struct.unpack_from('<I', img, PTR)[0] + G)
        for n in range(12):
            with self.subTest(n=n): self.assertEqual(self.a64(bytes(img), res, n), self.a32(bytes(img), n))


SKIP = ('thumb_b', 'thumb_cbz', 'thumb_svc', 'thumb_udf', 'thumb_it', 'thumb_tb', 'thumb_mov_pc', 'thumb_add_pc', 'thumb_undef', 'arm_MRC', 'arm_MCR')   # the program's, or none
MEMORY = ('arm_LD', 'arm_ST', 'thumb_ld', 'thumb_st', 'thumb_dual', 'vfp_VLD', 'vfp_VST', 'v8_VLD', 'v8_VST', 'vfp_VPUSH', 'vfp_VPOP')


@unittest.skipIf(D.U is None, 'Unicorn is not installed (PC test bench only)')
class Instructions(unittest.TestCase):
    """random instructions, alone or under an IT, from random states: what Unicorn runs and the decoder takes must end the same"""
    PAD = b'\x00\xbf' * 6

    @classmethod
    def setUpClass(cls):
        U, UA = D.U, D.UA
        cls.r = D.Runner()
        cls.u = U.Uc(U.UC_ARCH_ARM, U.UC_MODE_THUMB); cls.u.ctl_set_cpu_model(UA.UC_CPU_ARM_MAX)
        cls.u.mem_map(D.A32_CODE, 0x10000); cls.u.mem_map(D.DATA, D.DATA_SIZE)

    def reference(self, code, st):
        u, UA = self.u, D.UA
        u.mem_write(D.A32_CODE, code + self.PAD); u.ctl_remove_cache(D.A32_CODE, D.A32_CODE + 0x10000)
        u.mem_write(D.DATA, st.mem)
        u.reg_write(UA.UC_ARM_REG_CPSR, st.nzcv | st.q << 27 | st.ge << 16 | 0x30)
        for r, v in zip(D.A32_REGS, st.regs): u.reg_write(r, v)
        u.reg_write(UA.UC_ARM_REG_FPEXC, 1 << 30); u.reg_write(UA.UC_ARM_REG_FPSCR, st.fpscr)
        for i, v in enumerate(st.d): u.reg_write(UA.UC_ARM_REG_D0 + i, v)
        u.emu_start(D.A32_CODE | 1, D.A32_CODE + len(code), count=20)
        cpsr = u.reg_read(UA.UC_ARM_REG_CPSR)
        return D.State(tuple(u.reg_read(r) for r in D.A32_REGS), cpsr & 0xF0000000, bytes(u.mem_read(D.DATA, D.DATA_SIZE)), (), cpsr >> 27 & 1, cpsr >> 16 & 15,
                       tuple(u.reg_read(UA.UC_ARM_REG_D0 + i) for i in range(32)), u.reg_read(UA.UC_ARM_REG_FPSCR) & D.FPSCR_MASK)

    def translation(self, code):
        """the A64 code, its exits at the harness's stub, or None when an instruction has none"""
        img = bytes(D.A32_CODE) + code + self.PAD
        with module.more(): out, _ = module.emit(img, discover.walk(img, D.A32_CODE, len(code), [D.A32_CODE]), D.HOST, lambda g: None)
        if out.undefs: return None
        words = list(out.words)
        for i, w in enumerate(words):   # the exits' b to the veneers at 0 and 16
            if w >> 26 == 5 and D.HOST + 4 * (i + thumb.sext(w & 0x3FFFFFF, 26)) in (0, 16): words[i] = A.b(D.HOST + 4 * i, D.STUB)
        return struct.pack(f'<{len(words)}I', *words)

    def test_random_instructions(self):
        rng, done = random.Random(38), collections.Counter()
        for _ in range(30000):
            h = rng.randrange(0xE000) if rng.random() < 0.25 else rng.choice((rng.randrange(0xE800, 0x10000), 0xEE00 | rng.randrange(256), 0xEA00 | rng.randrange(512), 0xF000 | rng.randrange(0x400)))
            code = struct.pack('<H', h) if h < 0xE800 else struct.pack('<HH', h, rng.getrandbits(16))
            op = thumb.decode(bytes(4) + code + bytes(4), 4)
            f = op.f
            n = f.get('n', 13) >> (2 if op.name == 'v8_VLD_all_lanes' else 0)   # that one's n has the element count below it
            if op.name.startswith(SKIP) or discover.leaves(op.name, f) or n == 15 and op.name.startswith(MEMORY) or op.name.endswith('_lit'): continue
            if op.name in ('asimd_VUZP', 'asimd_VZIP', 'asimd_VTRN') and (f['D'], f['d']) == (f['M'], f['m']): continue   # one register twice: UNKNOWN
            if rng.random() < 0.15: code = struct.pack('<H', 0xBF08 | rng.randrange(14) << 4) + code
            st = D.random_state(rng); regs = list(st.regs)
            if op.name.startswith(MEMORY):   # addresses inside the data window
                if isinstance(f.get('m'), int) and f['m'] < 15 and (op.name.endswith('_reg') or op.name.startswith('v8_')): regs[f['m']] = rng.randrange(2048) * 8
                regs[n] = D.DATA + 0x8000
            st = st._replace(regs=tuple(regs), d=D.random_fp(rng), fpscr=rng.choice(D.FPSCR_MODES) | rng.getrandbits(4) << 28)
            try: want = self.reference(code, st)
            except D.U.UcError: continue   # not an instruction, or one with registers it does not allow
            host = self.translation(code)
            if host is None: continue
            got = self.r.run_a64(Block(host, 0, {}), st)._replace(exit=())
            self.assertEqual(got, want, f'{op} {code.hex()} regs {[hex(x) for x in st.regs]} nzcv {st.nzcv:#x} fpscr {st.fpscr:#x}')
            done[op.name] += 1
        self.assertGreater(len(done), 150, sorted(done))
        self.assertGreater(sum(done.values()), 8000)


if __name__ == '__main__':
    unittest.main()
