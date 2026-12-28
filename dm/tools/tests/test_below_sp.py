"""x18 sites of a function that gives its stack back and keeps reading what it left under sp (peanuts-native #2480: WWE 2K18 v327680 main+0x261724), and three jump tables other
rewriters needed a form of their own for, which jump_prove reads here without one (peanuts-native #856, #2480, #2513). Made-up code: no game file."""
import ast, re, struct, sys, unittest
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
import jump_prove
from nso_asm import ADRP, ADDI, SUBI, ADDR, B, BR, LDP, NOP, STP

RET = 0xd65f03c0
tree = ast.parse((TOOLS / 'patch_nso.py').read_text(encoding='utf-8'))


def functions(names, scope):
    body = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names]
    assert len(body) == len(names)
    exec(compile(ast.Module(body=body, type_ignores=[]), 'patch_nso.py', 'exec'), scope)
    return scope


class Sites(unittest.TestCase):
    TABLE = [0xa9be33ee, 0xa90143ed, 0x910003ed, 0x910083ff]   # stp x14,x12,[sp,#-0x20]!; stp x13,x16,[sp,#0x10]; mov x13,sp; add sp,sp,#0x20
    USE = 0xf86179a0   # ldr x0,[x13,x1,lsl #3]

    def found(self, words, sites):
        img = bytearray(struct.pack(f'<{len(words)}I', *words))
        s = functions(['below_sp_sites'], dict(Cs=Cs, CS_ARCH_ARM64=CS_ARCH_ARM64, CS_MODE_ARM=CS_MODE_ARM, re=re, struct=struct, IMG=img, func_of=lambda a: (0, len(img))))
        return s['below_sp_sites'](sites)

    def test_sites_after_the_stack_is_given_back(self):
        self.assertEqual(self.found([ADDI(18, 18, 1)] + self.TABLE + [self.USE, ADDI(18, 18, 1), RET], [0, 24]), {24: 0x20})   # the site before the table keeps the plain save

    def test_not_where_nothing_reads_it(self):
        self.assertEqual(self.found(self.TABLE + [NOP, ADDI(18, 18, 1), RET], [20]), {})

    def test_not_past_a_branch(self):
        self.assertEqual(self.found(self.TABLE[:3] + [0x14000002] + self.TABLE[3:] + [self.USE, ADDI(18, 18, 1), RET], [24]), {})

    def test_not_at_a_function_end(self):   # mov x9,sp; str x8,[sp]; add sp,sp,#0x30; ret, with other code that reads x9 after it in a stretch without unwind entries
        for end in (RET, 0x94000004, 0xaa0003e9):   # ret; bl; mov x9,x0
            self.assertEqual(self.found([0x910003e9, 0xf90003e8, 0x9100c3ff, end, NOP, 0xf9400120, ADDI(18, 18, 1), RET], [24]), {})

    def test_a_usual_frame_is_none(self):   # stp x29,x30,[sp,#-0x20]!; mov x29,sp; ldr x0,[x29,#0x10]; ...; ldp x29,x30,[sp],#0x20
        self.assertEqual(self.found([0xa9be7bfd, 0x910003fd, 0xf9400ba0, ADDI(18, 18, 1), 0xa8c27bfd, RET], [12]), {})


class Emitted(unittest.TestCase):
    """The site's own code: the scratch save under the data, sp back before every exit, and nothing changed for a site without such data"""
    def emit(self, name, word, bias):
        md = Cs(CS_ARCH_ARM64, CS_MODE_ARM); md.detail = True
        out = []
        dis = lambda w, a: next(md.disasm(struct.pack('<I', w), a))
        s = functions([name], dict(struct=struct, BELOW_SP={0x100: bias} if bias else {}, pick=lambda used: (9, 10), regs_in=lambda i: set(), sp_delta=lambda i: 0, here=lambda: 0x1000 + 4 * len(out),
                                   emit=out.append, emit_tp=lambda t: None, emit_slot_addr=lambda *a: None, LDRX=lambda a, b: NOP, STRX=lambda a, b: NOP, subst=lambda i, r: NOP, dis=dis,
                                   STP=STP, LDP=LDP, SUBI=SUBI, ADDI=ADDI, BX=B))
        s[name](dis(word, 0x100))
        return out

    def test_plain(self):
        a, b = self.emit('site_plain', ADDI(18, 18, 1), 0), self.emit('site_plain', ADDI(18, 18, 1), 0x20)
        self.assertEqual(b[0], SUBI(31, 31, 0x20)); self.assertEqual(b[1:-2], a[:-1]); self.assertEqual(b[-2], ADDI(31, 31, 0x20))
        self.assertNotIn(SUBI(31, 31, 0x20), a)

    def test_conditional_branch(self):
        word = 0xb4000000 | 8 << 5 | 18   # cbz x18, +0x20
        a, b = self.emit('site_cond', word, 0), self.emit('site_cond', word, 0x410)
        self.assertEqual(len(b), len(a) + 3); self.assertEqual(b[0], SUBI(31, 31, 0x410))
        cond = next(i for i, w in enumerate(b) if w >> 24 == 0xb4)
        taken = cond + (b[cond] >> 5 & 0x7ffff)
        for start in (cond + 1, taken):   # both ways out: the scratch registers, sp, the branch
            self.assertEqual(b[start:start + 2], [LDP(9, 10, 31, -16), ADDI(31, 31, 0x410)]); self.assertEqual(b[start + 2] >> 26, 5)


class Tables(unittest.TestCase):
    T = 0x4100

    def setUp(self): self.pads, jump_prove.landing_pads = jump_prove.landing_pads, lambda img: {}
    def tearDown(self): jump_prove.landing_pads = self.pads

    def read(self, words, targets):
        img = bytearray(0x5000)
        for i, t in enumerate(targets): struct.pack_into('<i', img, self.T + 4 * i, t - self.T)
        md = Cs(CS_ARCH_ARM64, CS_MODE_ARM); md.detail = True
        ins = [p for i, w in enumerate(words) for p in md.disasm(struct.pack('<I', w), 4 * i)]
        return list(jump_prove.prove(img, [(0, 4 * len(words))], ins, 0, 4 * len(words), True)[0].values())

    def base(self, reg, at): return [ADRP(reg, at, self.T), ADDI(reg, reg, self.T & 0xfff)]

    def test_index_masked_and_bounded_by_a_bit(self):   # Resident Evil Revelations 2 main+0xc44180
        t = [36 + 4 * i for i in range(8)]
        words = self.base(13, 0) + [0x37180000 | (24 >> 2) << 5 | 17, 0x92400e32, NOP, 0xb8b279b2, ADDR(18, 18, 13), BR(18), RET] + [NOP] * 9 + [RET]   # tbnz w17,#3; and x18,x17,#0xf; ldrsw x18,[x13,x18,lsl #2]
        self.assertEqual(self.read(words, t), [t])

    def test_check_far_from_the_branch(self):   # Resident Evil Revelations 2 main+0xd19b08
        t = [100 + 4 * i for i in range(4)]
        words = [0x2a0303f2, 0x71000e5f, 0x54000008 | (88 >> 2) << 5] + self.base(13, 12) + [0xb8b279b0] + [NOP] * 16 + [ADDR(18, 16, 13), BR(18), RET] + [NOP] * 5 + [RET]   # cmp w18,#3; b.hi; ldrsw x16
        self.assertEqual(self.read(words, t), [t])

    def test_load_between_the_check_and_the_table(self):   # WWE 2K18 main+0x1702434
        t = [52 + 4 * i for i in range(4)]
        words = [0x2a1b03f2] + [NOP] * 4 + [0x71000f7f, 0x54000008 | (28 >> 2) << 5] + self.base(9, 28) + [0xf9402ffb, 0xb8b27932, ADDR(18, 18, 9), BR(18)] + [NOP] * 4 + [RET]
        self.assertEqual(self.read(words, t), [t])

    def test_store_after_the_check_and_move_before_the_branch(self):   # Brothers: A Tale of Two Sons main+0x50733c
        t = [52 + 4 * i for i in range(5)]
        words = self.base(11, 0) + [0x2a0303e5, B(12, 24), NOP, RET, 0x7100107f, 0xb9000246, 0x54000008 | (52 >> 2) << 5, 0xb8a57972, ADDR(18, 18, 11), 0xaa0d03e3, BR(18)] + [NOP] * 8 + [RET]
        self.assertEqual(self.read(words, t), [t])


if __name__ == '__main__': unittest.main()
