"""patch_nso.py's search for exclusive loads and stores without ordering (exclusive_order_sites), on words assembled by clang, without game files. From seedds/nxnative (MIT, e3ad8255b); the end to end
part is 3decker-NX's: a made-up module rewritten with the rule and with a game's way out (plain_exclusives)."""
import ast
from pathlib import Path
import os
import re
import same_drive   # noqa: F401  (temporary files on this tree's drive)
import struct
import subprocess
import sys
import tempfile
from typing import Any
import unittest

try:
    import capstone
    HAVE_REWRITER = capstone.cs_version()[0] == 5
except ImportError: HAVE_REWRITER = False
TOOL = Path(__file__).resolve().parents[1] / 'patch_nso.py'

tree = ast.parse((Path(__file__).resolve().parents[1] / 'patch_nso.py').read_text(encoding='utf-8'))   # the program loads and rewrites an image: compile only the search
ns: dict[str, Any] = {'struct': struct, 're': re}
exec(compile(ast.Module([n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'exclusive_order_sites'], []), 'patch_nso.py', 'exec'), ns)
find = ns['exclusive_order_sites']

def img(*w): return b''.join(struct.pack('<I', x) for x in w)
NOP = 0xD503201F
# clang -target arm64-apple-macos: each without ordering, the same with it (bit 15)
UNORDERED = {'ldxrb w1,[x2]': 0x085F7C41, 'ldxrh w1,[x2]': 0x485F7C41, 'ldxr w1,[x2]': 0x885F7C41, 'ldxr x1,[x2]': 0xC85F7C41,
             'ldxp w1,w3,[x2]': 0x887F0C41, 'ldxp x1,x3,[x2]': 0xC87F0C41,
             'stxrb w4,w1,[x2]': 0x08047C41, 'stxrh w4,w1,[x2]': 0x48047C41, 'stxr w4,w1,[x2]': 0x88047C41, 'stxr w4,x1,[x2]': 0xC8047C41,
             'stxp w4,w1,w3,[x2]': 0x88240C41, 'stxp w4,x1,x3,[x2]': 0xC8240C41}
OTHERS = {'ldaxr w1,[x2]': 0x885FFC41, 'stlxp w4,x1,x3,[x2]': 0xC8248C41, 'cas w4,w1,[x2]': 0x88A47C41, 'casp w4,w5,w0,w1,[x2]': 0x08247C40,
          'casp x4,x5,x0,x1,[x2]': 0x48247C40, 'ldar w1,[x2]': 0x88DFFC41, 'stlr w1,[x2]': 0x889FFC41,
          'ldxr w1,[x2] with Rt2 not all ones (unallocated)': 0x885F0041, 'nop': NOP}

class ExclusiveOrder(unittest.TestCase):
    def test_every_unordered_form_found(self):
        for name, w in UNORDERED.items():
            code = img(NOP, w, NOP)
            self.assertEqual(find(code, [(0, len(code))]), [4], name)
            self.assertEqual(w | 0x8000, w + 0x8000, name)   # bit 15 is clear: setting it gives the ordered form

    def test_ordered_and_other_atomics_left_alone(self):
        for name, w in OTHERS.items():
            code = img(NOP, w, NOP)
            self.assertEqual(find(code, [(0, len(code))]), [], name)

    def test_a_whole_loop(self):   # Breath of the Wild 1.6.0 main+0x13a0784: ldxr w9,[x23]; cbnz w9; stxr w9,w8,[x23]; cbnz w9: the load and the store
        code = img(0x885F7EE9, 0x35FFFFE9, 0x88097EE8, 0x35FFFFA9)
        self.assertEqual(find(code, [(0, len(code))]), [0, 8])

    def test_futex_shapes(self):   # FIFA 23 1.0.3 main+0xf838 (free: take it), +0xf86c (count + 1), +0xf8c8 (spin)
        code = img(0xC85F7E89, 0xB50000C9, 0x52800029, 0xC80A7E89, 0x35FFFF8A, 0xC85F7E88, 0x91000508, 0xC8097E88, 0x35FFFFA9, 0xC80A7E89, 0x3400012A, 0xC85F7E8A, 0xB4FFFFAA)
        self.assertEqual(find(code, [(0, len(code))]), [0, 12, 20, 28, 36, 44])

    def test_only_aligned_words(self):   # the forms' top byte at another position is not an instruction
        code = bytes([0x41, 0x7C, 0x5F, 0x88, 0x00]) + img(NOP, NOP)[:7]
        self.assertEqual(find(code, [(0, len(code))]), [0])
        shifted = b'\x00\x00' + img(UNORDERED['stxr w4,w1,[x2]']) + b'\x00\x00'
        self.assertEqual(find(shifted, [(0, len(shifted))]), [])

    def test_ranges_are_respected(self):   # data blocks between code ranges
        w = UNORDERED['ldxr x1,[x2]']
        code = img(w, NOP, w, NOP, w)
        self.assertEqual(find(code, [(0, 4), (8, 12)]), [0, 8])
        self.assertEqual(find(code, [(4, 8), (12, 16)]), [])
        self.assertEqual(find(code, [(16, 20)]), [16])


GAME = '0100000000009956'   # a made-up title: its profile is outside the repository (DM_GAMES_DIR)
START, RET = 0x100, 0xD65F03C0
WORDS = [0x885F7C41, 0x11000421, 0x88047C41, 0x35FFFFA4,    # ldxr w1,[x2]; add; stxr w4,w1,[x2]; cbnz w4: a counter
         0xD53BD060,                                       # mrs x0, tpidrro_el0: a site of another kind
         0x885F7EE9, 0x35FFFFE9, 0x88097EE8, 0x35FFFFA9, NOP,   # the lock acquire acquire_lock_sites knows
         0xC87F0C41, 0xC8240C41, RET]                      # ldxp, stxp
PLAIN = [START + 4 * i for i in (0, 2, 5, 7, 10, 11)]


def rewrite(rule):
    from test_nso import make_nso
    from test_nso_match import image
    raw = image({START: WORDS})
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp); src = t / 'main'; src.write_bytes(make_nso((raw[:0x1000], raw[0x1000:0x3000], raw[0x3000:])))
        d = t / 'games' / GAME; d.mkdir(parents=True)
        if rule: (d / 'patches.py').write_text("RULES = {'plain_exclusives': 'a test'}\n", encoding='utf-8')
        r = subprocess.run([sys.executable, '-X', 'utf8', str(TOOL), str(src), tmp, 'main', '--target', 'android'],
                           env=dict(os.environ, DM_GAME=GAME, DM_GAMES_DIR=str(d.parent), DM_REWRITE_J='1', DM_REWRITE_NATIVE='0'), capture_output=True, text=True, encoding='utf-8')
        if r.returncode: raise AssertionError(r.stdout + r.stderr)
        runs = [line.split('\t') for line in (t / 'main.changed.tsv').read_text(encoding='utf-8').splitlines() if not line.startswith('#')]
        return bytes(raw), (t / 'main.patched.bin').read_bytes(), [(int(c[0], 16), int(c[1], 16), c[2] if len(c) > 2 else '') for c in runs], (t / 'main.orig.bin').read_bytes()


def words(b): return struct.unpack_from(f'<{len(WORDS)}I', b, START)


@unittest.skipUnless(HAVE_REWRITER, 'the rewriter needs Capstone 5')
class Rewritten(unittest.TestCase):
    def test_every_game(self):
        raw, out, runs, orig = rewrite(False)
        a, b = words(raw), words(out)
        for i, (x, y) in enumerate(zip(a, b)):
            if START + 4 * i in PLAIN: self.assertEqual(y, x | 0x8000)
            elif i not in (4, 6): self.assertEqual(y, x)   # 6: the lock is a spin wait, whose second pass runs from a copy
        self.assertNotEqual(a[4], b[4])
        # the ordered words are runs of their own kind, and the file's bytes are kept for every run
        self.assertEqual([(o, n) for o, n, k in runs if k == 'o'], [(START, 4), (START + 8, 4), (START + 28, 4), (START + 40, 8)])
        self.assertTrue(any(o <= START + 16 and START + 28 <= o + n and not k for o, n, k in runs))   # the site and the spin wait: not a cheat's to write
        self.assertEqual(orig, b''.join(raw[o:o + n] for o, n, _ in runs))

    def test_a_games_way_out(self):
        raw, out, _, _ = rewrite(True)
        a, b = words(raw), words(out)
        self.assertEqual([i for i in range(len(a)) if a[i] != b[i]], [4, 5, 6])   # the other site, the known lock's load and its spin wait, as before
        self.assertEqual(b[5], a[5] | 0x8000)


if __name__ == '__main__':
    unittest.main()
