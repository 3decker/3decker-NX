"""3DECKER-NX: two forms the rewriter stopped on: an exclusive window the code reaches its store of through a b over another block (Plants vs. Zombies: Battle for Neighborville), and an
eh_frame_hdr that omits its search table (Night in the Woods). Synthetic modules through the real rewriter; no game files"""
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_nso import make_nso  # noqa: E402
from test_nso_match import image, RET  # noqa: E402
import nso_code  # noqa: E402

TOOLS = Path(__file__).resolve().parents[1]
NOP, START = 0xd503201f, 0x100


def bcond(at, to, cond): return 0x54000000 | ((to - at) >> 2 & 0x7ffff) << 5 | cond


# Plants vs. Zombies: Battle for Neighborville main+0x4e9064's shape (the registers are the game's in the head; the block between is made up)
WORDS = (
    0xc87f4592,                       # 100: ldxp x18, x17, [x12]      (the rewriter orders it: ldaxp)
    0xeb0a025f,                       # 104: cmp x18, x10
    bcond(0x108, 0x118, 1),           # 108: b.ne between
    0xeb0b023f,                       # 10c: cmp x17, x11
    bcond(0x110, 0x118, 1),           # 110: b.ne between
    0x14000004,                       # 114: b tail
    0xaa1203e0,                       # 118: between: mov x0, x18      (an x18 site of its own)
    0xf9400001,                       # 11c: ldr x1, [x0]
    RET,                              # 120: ret
)


def words(tail_at=0x124, between=()):
    head = list(WORDS[:9]); head[5] = 0x14000000 | (tail_at - 0x114) >> 2
    body = list(between)
    at = START + 4 * (9 + len(body)); assert at == tail_at
    return head + body + [0x91000652,                                   # tail: add x18, x18, #1
                          0xc8304592,                                   # stxp w16, x18, x17, [x12]
                          0x35000010 | ((START - (at + 8)) >> 2 & 0x7ffff) << 5,   # cbnz w16, head
                          RET]


class Rewrites(unittest.TestCase):
    def rewrite(self, raw):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        src = Path(tmp.name) / 'main'; src.write_bytes(make_nso((raw[:0x1000], raw[0x1000:0x3000], raw[0x3000:])))
        run = subprocess.run([sys.executable, str(TOOLS / 'patch_nso.py'), str(src), tmp.name, 'main', '--target', 'android'],
                             env=dict(os.environ, DM_GAME='010015100B514000', DM_REWRITE_J='1'), capture_output=True, text=True)
        return run, Path(tmp.name)


class SplitWindow(Rewrites):
    def test_head_and_tail_run_from_one_copy(self):
        run, out = self.rewrite(image({START: words()}))
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn('split exclusive windows: 100', run.stdout)
        img = (out / 'main.patched.bin').read_bytes()
        md = Cs(CS_ARCH_ARM64, CS_MODE_ARM); md.detail = True
        at = lambda a: next(md.disasm(img[a:a + 4], a))
        self.assertEqual(at(START).mnemonic, 'b')
        stub = at(START).operands[0].imm
        ins = list(md.disasm(img[stub:stub + 200], stub))
        k = next(i for i, x in enumerate(ins) if x.mnemonic == 'ldaxp')
        ld, c1, b1, c2, b2, jump, add, st, back = ins[k:k + 9]
        self.assertEqual([x.mnemonic for x in (c1, b1, c2, b2, jump, add, st, back)], ['cmp', 'b.ne', 'cmp', 'b.ne', 'b', 'add', 'stlxp', 'cbnz'])
        self.assertEqual(jump.operands[0].imm, add.address)                 # the head goes to the tail's copy, with no memory access between them
        self.assertEqual(back.operands[-1].imm, ld.address)                 # a lost store tries again in the copy
        stand_in = ld.reg_name(ld.operands[0].reg)
        self.assertNotEqual(stand_in, 'x18'); self.assertEqual(st.reg_name(st.operands[1].reg), stand_in)
        self.assertNotIn('x18', ' '.join(x.op_str for x in ins[k:k + 9]))
        for br in (b1, b2):                                                 # an unequal pair leaves to the block between
            self.assertEqual(at(br.operands[-1].imm).mnemonic, 'str'); self.assertEqual(at(br.operands[-1].imm + 8).operands[0].imm, 0x118)
        self.assertEqual(at(back.address + 12).operands[0].imm, 0x130)     # a stored pair goes on after the tail
        self.assertEqual(img[0x11c:0x124], struct.pack('<2I', *WORDS[7:9]))   # the block between is the file's, but for its own x18 site
        self.assertNotEqual(img[0x118:0x11c], struct.pack('<I', WORDS[6]))
        sites = (out / 'main.sites.tsv').read_text(encoding='utf-8')
        self.assertIn('0x100\tW\t0x118\n0x124\tW\t0x130\n', sites); self.assertIn('0x118\tx18', sites)
        runs = [l.split('\t') for l in (out / 'main.changed.tsv').read_text(encoding='utf-8').splitlines() if l[0] != '#']
        changed = {a for r in runs for a in range(int(r[0], 16), int(r[0], 16) + int(r[1], 16), 4)}
        self.assertLessEqual(set(range(0x100, 0x11c, 4)) | set(range(0x124, 0x130, 4)), changed); self.assertFalse({0x11c, 0x120} & changed)

    def test_nothing_else_may_enter_it(self):
        for to in (0x104, 0x124, 0x128):   # the head's inside, the tail's start, its store
            with self.subTest(to=hex(to)):
                run, _ = self.rewrite(image({START: words(), 0x400: [0xb4000000 | ((to - 0x400) >> 2 & 0x7ffff) << 5, RET]}))   # cbz x0 of another function
                self.assertNotEqual(run.returncode, 0); self.assertIn('branch into window 400', run.stderr)
        run, _ = self.rewrite(image({START: words(), 0x400: [0xb4000000 | ((START - 0x400) >> 2 & 0x7ffff) << 5, RET]}))   # its first instruction may be
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)

    def test_a_block_that_falls_into_the_tail_still_stops(self):
        run, _ = self.rewrite(image({START: words(0x128, [NOP])}))
        self.assertNotEqual(run.returncode, 0); self.assertNotIn('split exclusive', run.stdout)


class NoSearchTable(Rewrites):
    """image()'s .eh_frame with its header cut to the 8 bytes that point to it, as Night in the Woods 1.0.2's"""
    FNS = {0x100: [0xaa1203e0, NOP, RET], 0x140: [NOP, RET]}

    def tableless(self, dead=True):
        raw = image(self.FNS)
        records = [(0, None)] + [(s, 4 * len(w)) for s, w in sorted(self.FNS.items())]
        if dead: records += [('self', 16), ('zero', 16), (0x140, 0)]   # records the linker left of functions it dropped
        raw[0x3000:0x3300] = bytes(0x300)
        struct.pack_into('<ii', raw, 0x30, 0x3000 - 0x20, 0x3008 - 0x20)
        raw[0x3000:0x3004] = bytes((1, 0x1b, 0xff, 0xff)); struct.pack_into('<i', raw, 0x3004, 4)
        cie = 0x3008; struct.pack_into('<II', raw, cie, 16, 0); raw[cie + 8:cie + 17] = b'\x01zR\0\x04\x78\x1e\x01\x1b'
        o = cie + 20
        for pc, n in records[1:]:
            field = o + 8
            struct.pack_into('<IIiI', raw, o, 16, o + 4 - cie, {'self': 0, 'zero': -field}.get(pc, pc if isinstance(pc, str) else pc - field), n); o += 20
        return raw

    def test_functions_come_from_the_records(self):
        self.assertEqual(nso_code.fde_ranges(self.tableless()), [(0x100, 0x10c), (0x140, 0x148)])
        self.assertTrue(nso_code.table_omitted(self.tableless())); self.assertFalse(nso_code.table_omitted(image(self.FNS)))

    def test_the_rewrite_is_the_one_of_the_same_module_with_its_table(self):
        a, out_a = self.rewrite(self.tableless()); b, out_b = self.rewrite(image(self.FNS))
        self.assertEqual((a.returncode, b.returncode), (0, 0), a.stderr + b.stderr)
        self.assertEqual((out_a / 'main.patched.bin').read_bytes()[0x100:0x1000], (out_b / 'main.patched.bin').read_bytes()[0x100:0x1000])

    def test_an_empty_header_and_a_short_one_are_read_as_before(self):
        raw = self.tableless(); struct.pack_into('<ii', raw, 0x30, 0, 0); self.assertEqual(nso_code.fde_table(raw), [])   # MOD0 itself (a mod's own subsdk)
        raw = image(self.FNS); raw[0x3003] = 0xff; self.assertEqual(nso_code.fde_table(raw), [])   # a count without a table


if __name__ == '__main__': unittest.main()
