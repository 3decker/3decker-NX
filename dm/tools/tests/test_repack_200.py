"""What the versions that prepare every game again bring to the rewriter, on made-up modules without game files: a store between a jump table's bounds check and its branch (Atelier Escha & Logy DX),
a jump table a profile registers (MY HERO ONE'S JUSTICE 2), and a main whose code is longer than a branch reaches (Hello Kitty Party Land 151.8 MB, Another Eden Begins 187 MB)."""
import ast
import os
from pathlib import Path
import same_drive   # noqa: F401  (temporary files on this tree's drive)
import struct
import subprocess
import sys
import tempfile
from typing import Any
import unittest

TOOLS = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(TOOLS), str(Path(__file__).resolve().parent)]
from nso_asm import ADDI, ADDR, ADRP, B, BR, NOP
from test_branch_hops import rewriter
from test_nso import make_nso
from test_nso_match import image
from test_jump_copies import mov, scope

RET, BODY = 0xD65F03C0, 0xAA0103E0   # BODY: mov x0, x1
GAME, BUILD = '0100000000009957', bytes(range(16)).hex()   # a made-up title: its profile is outside the repository (DM_GAMES_DIR)


def rewrite(nso, tmp, patches='', timeout=300, **env):
    t = Path(tmp); (t / 'main').write_bytes(nso)
    d = t / 'games' / GAME; d.mkdir(parents=True, exist_ok=True)
    if patches: (d / 'patches.py').write_text(patches, encoding='utf-8')
    return subprocess.run([sys.executable, '-X', 'utf8', str(TOOLS / 'patch_nso.py'), str(t / 'main'), tmp, 'main', '--target', 'android'],
                          env=dict(os.environ, DM_GAME=GAME, DM_GAMES_DIR=str(d.parent), DM_REWRITE_J='1', **env), capture_output=True, text=True, encoding='utf-8', timeout=timeout)


class StoreBeforeTheBranch(unittest.TestCase):
    def recognize(self, *between):
        # mov w12,w3; 20 others; cmp w3,#7; <between>; b.hi; ldrsw x18,[x17,x12,lsl #2]; add x18,x18,x17; br x18
        words = [mov(12, 3, False)] + [NOP] * 20 + [0x71001C7F, *between, 0x54000208, 0xB8AC7A32, 0x8B110252, 0xD61F0240]
        from capstone import CS_ARCH_ARM64, CS_MODE_ARM, Cs
        md = Cs(CS_ARCH_ARM64, CS_MODE_ARM); md.detail = True
        ins = list(md.disasm(struct.pack(f'<{len(words)}I', *words), 0)); self.assertEqual(len(ins), len(words))
        return scope['check_before_copy'](ins, ins[-16:], ins[-3], {'w12'}, 'x17')

    def test_a_plain_store_is_stepped_over(self):
        for words in ((), (0xB82B6A43,), (0xB82B6A43, 0xB9000003)):   # str w3,[x18,x11]; str w3,[x0]
            with self.subTest(words=words):
                got: Any = self.recognize(*words); self.assertIsNotNone(got); self.assertEqual((got.mnemonic, got.op_str), ('cmp', 'w3, #7'))

    def test_anything_else_is_refused(self):
        for word in (0x52800103, 0x6B01001F, 0xB8404D03, 0xB8004D03, NOP):   # mov w3,#8; cmp w0,w1; ldr w3,[x8,#4]!; str w3,[x8,#4]! (writes its base); nop
            with self.subTest(word=hex(word)): self.assertIsNone(self.recognize(word))


class RegisteredTable(unittest.TestCase):
    TABLE, TARGETS = 0x2040, [0x114, 0x118, 0x11C]
    WORDS = [ADRP(11, 0x100, 0x2040), ADDI(11, 11, 0x40), 0xB8AD796D, ADDR(18, 13, 11), BR(18), RET, RET, RET, RET]   # ldrsw x13,[x11,x13,lsl #2], with no bounds check at all

    def run_(self, patches, targets=None):
        raw = image({0x100: self.WORDS})
        for i, to in enumerate(targets or self.TARGETS): struct.pack_into('<i', raw, self.TABLE + 4 * i, to - self.TABLE)
        with tempfile.TemporaryDirectory() as tmp:
            r = rewrite(make_nso((raw[:0x1000], raw[0x1000:0x3000], raw[0x3000:])), tmp, patches)
            path = Path(tmp) / 'main.sites.tsv'
            rows = [l.split('\t') for l in path.read_text(encoding='utf-8').splitlines()] if path.exists() else []
        return r, [[int(x, 0) for x in row[2].split()] for row in rows if row[1:2] == ['T']]

    def table(self, build=BUILD, at=0x110): return f'JUMP_TABLES = {{{build!r}: {{{at:#x}: ({self.TABLE:#x}, {self.TARGETS})}}}}\n'

    def test_the_profiles_table_is_taken(self):
        r, got = self.run_(self.table()); self.assertEqual(r.returncode, 0, r.stdout + r.stderr); self.assertEqual(got, [self.TARGETS])

    def test_without_it_or_with_another_table_the_rewrite_stops(self):
        for what, (patches, targets) in {'none': ('', None), 'other build': (self.table('f' * 32), None), 'other br': (self.table(at=0x11C), None),
                                         'other bytes': (self.table(), [0x114, 0x118, 0x120]), 'outside the function': (self.table(), [0x114, 0x118, 0x400])}.items():
            with self.subTest(what=what):
                r, _ = self.run_(patches, targets); self.assertNotEqual(r.returncode, 0); self.assertIn('jump table 110', r.stderr)


class LooseHoles(unittest.TestCase):
    def slots(self, words, pointers=()):
        tree = ast.parse((TOOLS / 'patch_nso.py').read_text(encoding='utf-8'))
        import re
        text = struct.pack(f'<{len(words)}I', *words); n = -len(text) % 8
        ns: dict[str, Any] = {'re': re, 'struct': struct, 'ORIG_TEXT': text, 'IMG': bytearray(text + bytes(n) + struct.pack(f'<{len(pointers)}Q', *pointers)), 'RO_OFF': len(text) + n,
                              'TEXT_END': len(text), 'DATA_BLOCKS': []}
        exec(compile(ast.Module([n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'loose_holes'], []), 'patch_nso.py', 'exec'), ns)
        return ns['loose_holes']()

    def test_padding_but_not_its_last_nop(self):
        for end in (RET, B(0, 0x40), 0xD61F0200): self.assertEqual(self.slots([end, NOP, NOP, NOP, BODY]), [4, 8])
        self.assertEqual(self.slots([BODY, NOP, NOP, NOP, RET]), [])
        self.assertEqual(self.slots([RET, NOP, BODY]), [])

    def test_a_named_nop_is_left_alone(self):
        d = (8 - 24) >> 2
        for w in (0x14000000 | d & 0x3FFFFFF, 0x94000000 | d & 0x3FFFFFF, 0x54000000 | (d & 0x7FFFF) << 5, 0xB4000000 | (d & 0x7FFFF) << 5, 0x36000000 | (d & 0x3FFF) << 5, 0x10000000 | (d & 0x7FFFF) << 5):
            with self.subTest(w=hex(w)): self.assertEqual(self.slots([RET, NOP, NOP, NOP, NOP, BODY, w]), [4, 12])
        self.assertEqual(self.slots([RET, NOP, NOP, NOP, NOP, BODY], [8]), [4, 12])

    def test_taken_only_when_no_aligned_padding_is_in_reach(self):
        text = bytearray(struct.pack('<256I', *[RET] * 256))
        ns = rewriter(text, [0x100]); calls = []
        ns.update(_loose=None, NAME='main', loose_holes=lambda: calls.append(1) or [0x2F8])
        far = 0x2F0 + (1 << 27)
        self.assertEqual(ns['BX'](0, 0x200), B(0, 0x200)); self.assertEqual(calls, [])
        self.assertEqual(ns['BX'](far, 0x10), B(far, 0x2F8)); self.assertEqual(calls, [1])
        with self.assertRaisesRegex(AssertionError, 'no padding word'): ns['BX'](far, 0x20)   # the one word is used: said, and not looked for again
        self.assertEqual(calls, [1])


if __name__ == '__main__': unittest.main()
